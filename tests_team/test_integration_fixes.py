"""Regressions for Role 3 integration: portable ASR, credentials, imports, BM25."""
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import numpy as np
import pytest
from fastmcp import Client
from packaging.requirements import Requirement
from mediamind.library import dense_media as dense
from mediamind.api import library as workspace
from mediamind.agents import role2_handoff
from mediamind.connection import current_key,retrieval_key,HEADER
from mediamind.library.context_chunks import build as build_context
from mediamind.library.library_service import Library
from mediamind.library.speech_backend import backend,transcribe,faster_model
from mediamind.security.policy import Budget
from tests_team.test_source_documents import prepared
from scripts.import_rag import install


@pytest.mark.parametrize('system,machine,expected',[
    ('Windows','AMD64','faster-whisper'),('Linux','x86_64','faster-whisper'),
    ('Darwin','x86_64','faster-whisper'),('Darwin','arm64','mlx')])
def test_platform_selects_supported_asr(system,machine,expected):
    with patch('mediamind.library.speech_backend.platform.system',return_value=system),patch('mediamind.library.speech_backend.platform.machine',return_value=machine):
        assert backend()==expected


def test_faster_whisper_uses_cpu_int8_and_normalizes_words(monkeypatch,tmp_path):
    monkeypatch.setenv('FASTER_WHISPER_MODEL','tiny')
    word=SimpleNamespace(word=' Hello',start=0.,end=.5,probability=.99)
    segment=SimpleNamespace(text='Hello',start=0.,end=.5,avg_logprob=-.1,no_speech_prob=.01,words=[word])
    model=MagicMock();model.transcribe.return_value=(iter([segment]),SimpleNamespace(language='en'))
    whisper=SimpleNamespace(WhisperModel=MagicMock(return_value=model))
    faster_model.cache_clear()
    try:
        with patch('mediamind.library.speech_backend.backend',return_value='faster-whisper'),patch.dict(sys.modules,{'faster_whisper':whisper}):
            result,name=transcribe(np.zeros(16000,dtype=np.float32),None,tmp_path)
        whisper.WhisperModel.assert_called_once_with('tiny',device='cpu',compute_type='int8')
        assert name=='faster-whisper/tiny'
        assert result['segments'][0]['words'][0]['word']==' Hello'
        assert model.transcribe.call_args.kwargs['word_timestamps'] is True
        assert model.transcribe.call_args.kwargs['language'] is None
    finally:faster_model.cache_clear()


def test_mlx_path_and_missing_mlx_fallback(tmp_path):
    mlx=SimpleNamespace(transcribe=MagicMock(return_value={'language':'mr','segments':[]}))
    with patch('mediamind.library.speech_backend.backend',return_value='mlx'),patch.dict(sys.modules,{'mlx_whisper':mlx}):
        result,name=transcribe(np.zeros(16000), 'mr', tmp_path)
    assert name=='mlx-community/whisper-large-v3-turbo'
    assert mlx.transcribe.call_args.kwargs['language']=='mr'
    model=MagicMock();model.transcribe.return_value=(iter([]),SimpleNamespace(language='en'))
    with patch('mediamind.library.speech_backend.backend',return_value='mlx'),patch.dict(sys.modules,{'mlx_whisper':None}),patch('mediamind.library.speech_backend.faster_model',return_value=model):
        assert transcribe(np.zeros(16000),None,tmp_path)[1].startswith('faster-whisper/')


@pytest.mark.parametrize('metadata',[{'media_type':'image'}, {'mime':'image/png'}, {'media_type':'video','has_audio':False}])
def test_images_and_known_silent_media_never_import_asr(tmp_path,metadata):
    lib=Library(tmp_path)
    with lib.db() as db:db.execute('INSERT INTO sources VALUES(?,?,?,?)',('s','image.png','hash',json.dumps(metadata)))
    with patch.dict(sys.modules,{'mlx_whisper':None,'faster_whisper':None,'imageio_ffmpeg':None}):
        dense.speech(media=lib.media,out=lib.directory)
    with lib.db() as db:row=db.execute("SELECT status,details FROM stages WHERE source_id='s' AND stage='speech'").fetchone()
    assert row['status']=='complete' and json.loads(row['details'])['segments']==0


def test_old_silent_video_without_metadata_is_probed_before_asr(tmp_path):
    lib=Library(tmp_path)
    with lib.db() as db:db.execute('INSERT INTO sources VALUES(?,?,?,?)',('s','silent.mp4','hash','{}'))
    container=MagicMock();container.__enter__.return_value.streams.audio=[]
    with patch('av.open',return_value=container),patch.dict(sys.modules,{'mlx_whisper':None,'faster_whisper':None}):
        dense.speech(media=lib.media,out=lib.directory)
    with lib.db() as db:assert db.execute("SELECT status FROM stages WHERE source_id='s'").fetchone()[0]=='complete'


def test_speech_persists_timestamps_and_actual_backend(tmp_path):
    lib=Library(tmp_path)
    with lib.db() as db:db.execute('INSERT INTO sources VALUES(?,?,?,?)',('s','speech.mp4','hash',json.dumps({'language':'auto'})))
    container=MagicMock();container.__enter__.return_value.streams.audio=[object()]
    result={'language':'en','segments':[{'text':'Hello','start':0.,'end':.5,
            'words':[{'word':'Hello','start':0.,'end':.5,'probability':.99}]}]}
    vad=SimpleNamespace(VadOptions=lambda **kw:kw,get_speech_timestamps=lambda *a,**kw:[{'start':0,'end':16000}])
    with patch('av.open',return_value=container),patch.dict(sys.modules,{'faster_whisper.vad':vad}),\
         patch('subprocess.run',return_value=SimpleNamespace(stdout=np.ones(16000,dtype=np.float32).tobytes())),\
         patch('mediamind.library.speech_backend.transcribe',return_value=(result,'faster-whisper/tiny')):
        dense.speech(media=lib.media,out=lib.directory)
    with lib.db() as db:row=db.execute("SELECT * FROM evidence WHERE source_id='s'").fetchone()
    assert row['method']=='faster-whisper/tiny' and row['start']==0 and row['end']==.5
    assert json.loads(row['details'])['words'][0]['text']=='Hello'


def test_whisper_dependencies_match_windows_mac_and_linux():
    reqs=[Requirement(line) for line in (Path(__file__).parents[1]/'requirements.txt').read_text().splitlines() if line and not line.startswith('#')]
    for system,machine in [('win32','AMD64'),('darwin','x86_64'),('darwin','arm64'),('linux','aarch64')]:
        active={r.name for r in reqs if not r.marker or r.marker.evaluate({'sys_platform':system,'platform_machine':machine})}
        assert 'faster-whisper' in active
        assert ('mlx-whisper' in active)==(system=='darwin' and machine=='arm64')


@pytest.mark.parametrize('count',[1,2,3])
def test_small_keyword_libraries_retrieve_common_terms_but_not_unrelated(prepared,count):
    lib=prepared
    with lib.db() as db:
        db.execute('DELETE FROM evidence')
        for i in range(count):db.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?)',(f'travel:{i}','travel','speech',i,i+1,'Visit Kyoto in April.','test','{}'))
    lib.config={'retrieval_mode':'bm25'}
    assert lib.search_passages('Kyoto',rerank=False).passages
    assert lib.search_passages('volcanic tangerine',rerank=False).passages==[]
    assert lib.search_passages('the and is',rerank=False).passages==[]


def configured_context(lib,monkeypatch,tmp_path):
    lib.config.update(retrieval_backend='context',retrieval_mode='bm25',rerank_provider='openrouter')
    build_context(lib)
    config=tmp_path/'workspace.json';config.write_text(json.dumps(lib.config))
    monkeypatch.setenv('CITATION_INDEX_DIR',str(lib.directory));monkeypatch.setenv('ROLE2_WORKSPACE_CONFIG',str(config))


def test_page_key_reaches_fresh_handoff_libraries_and_reranker(prepared,monkeypatch,tmp_path):
    configured_context(prepared,monkeypatch,tmp_path)
    monkeypatch.setattr(workspace,'_key','page-test-key');monkeypatch.delenv('OPENROUTER_API_KEY',raising=False)
    seen=[]
    def rank(lib,query,allowed,kinds,mode,model,key):
        seen.append(key);return [{'id':'travel:1','score':1,'context':'Kyoto','semantic_similarity':.9}]
    with patch('mediamind.library.retrieval_candidates.rank',side_effect=rank),patch('mediamind.library.grounded_reranker.order',return_value=([{'id':'travel:1'}],{'model':'mock'})) as order:
        assert role2_handoff.retrieve('Kyoto',rerank=True)['passages']
        assert order.call_args.args[3]=='page-test-key'
        workspace._key='rotated-test-key'
        role2_handoff.retrieve('Kyoto',rerank=False)
    assert seen==['page-test-key','rotated-test-key']


def test_request_key_is_scoped_and_graph_uses_it(monkeypatch):
    from mediamind.agents.graph import tool
    monkeypatch.setattr(workspace,'_key','page-key')
    runtime=SimpleNamespace(context=SimpleNamespace(models=SimpleNamespace(key='request-key'),budget=Budget()))
    with patch('mediamind.agents.graph.invoke',side_effect=lambda *a:current_key()):
        assert tool(runtime,'single','search_passages',{'query':'Kyoto'})=='request-key'
    assert current_key()=='page-key'
    with retrieval_key('outer'):
        with retrieval_key('inner'):assert current_key()=='inner'
        assert current_key()=='outer'
    assert current_key()=='page-key'


def test_remote_mcp_forwards_key_outside_tool_args_and_trace(tmp_path,monkeypatch):
    from mediamind.agents.mcp_servers import invoke
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    script="""from mediamind.agents import mcp_servers as m
from mediamind.connection import current_key
m.role2_handoff.retrieve=lambda *a,**kw: {'key_received':current_key()=='transport-test-key'}
m.knowledge.run(transport='http',host='127.0.0.1',port=PORT)
""".replace('PORT',str(port))
    env={**os.environ,'OPENROUTER_API_KEY':'','PYTHONPATH':str(Path(__file__).parents[1]/'src')}
    with (tmp_path/'mcp.log').open('w') as log:
        process=subprocess.Popen([sys.executable,'-c',script],cwd=Path(__file__).parents[1],env=env,stdout=log,stderr=log)
        try:
            deadline=time.monotonic()+20
            while True:
                try:
                    with socket.create_connection(('127.0.0.1',port),timeout=.2):break
                except OSError:
                    if process.poll() is not None or time.monotonic()>deadline:pytest.fail('Test MCP server failed to start')
                    time.sleep(.1)
            monkeypatch.setenv('MCP_KNOWLEDGE_URL',f'http://127.0.0.1:{port}/mcp')
            budget=Budget()
            with retrieval_key('transport-test-key'):
                result=invoke('search_passages',{'query':'Kyoto','rerank':False},budget,'single')
            assert result['key_received'] is True
            assert 'transport-test-key' not in json.dumps(budget.trace)
        finally:
            process.terminate();process.wait(timeout=10)


def snapshot(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript('CREATE TABLE sources(id TEXT); CREATE TABLE evidence(id TEXT); CREATE TABLE text_vectors(id TEXT); CREATE TABLE source_documents(id TEXT);')
        db.execute("INSERT INTO sources VALUES('original')");db.commit()


def test_import_closes_both_connections_before_windows_replace(tmp_path,monkeypatch):
    source=tmp_path/'RAG source #1.sqlite3';target=tmp_path/'target.sqlite3';snapshot(source)
    real=sqlite3.connect;handles=[];replace=Path.replace
    def connect(*args,**kwargs):
        db=real(*args,**kwargs);handles.append(db);return db
    def windows_replace(path,to):
        for handle in handles:
            with pytest.raises(sqlite3.ProgrammingError):handle.execute('SELECT 1')
        return replace(path,to)
    monkeypatch.setattr(sqlite3,'connect',connect);monkeypatch.setattr(Path,'replace',windows_replace)
    assert install(source,target)==target
    with closing(real(target)) as db:assert db.execute('SELECT id FROM sources').fetchone()[0]=='original'
    assert not list(tmp_path.glob('*.importing'))


def test_import_failure_preserves_existing_target_and_cleans_temp(tmp_path):
    source=tmp_path/'invalid.sqlite3';target=tmp_path/'existing.sqlite3'
    with closing(sqlite3.connect(source)):pass
    snapshot(target);original=target.read_bytes()
    with pytest.raises(ValueError,match='expected RAG'):install(source,target,replace=True)
    assert target.read_bytes()==original and not list(tmp_path.glob('*.importing'))


def test_writable_library_query_cache_survives_a_fresh_process(prepared):
    from mediamind.library.context_chunks import cache_queries,vector,CLOUD
    with patch('mediamind.library.context_chunks.OpenRouter.embed',return_value=[[1.,0.]]) as embed:
        cache_queries(prepared,['Kyoto'],CLOUD,'test-key')
    assert embed.call_count==1
    second=Library(prepared.directory)
    with patch('mediamind.library.context_chunks.OpenRouter.embed',side_effect=AssertionError('Cache should be shared')):
        assert vector(second,'Kyoto',CLOUD).tolist()==[1.,0.]
