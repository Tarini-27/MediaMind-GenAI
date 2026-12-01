"""Every current Role 2 MCP tool: typed result, annotation and failure behavior."""
import asyncio,json,os,socket,sqlite3,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
import pytest
from fastmcp import Client
from jsonschema import Draft202012Validator
from tests import test_workspace as fixtures
from capstone.library_service import LibraryError
from capstone.context_chunks import build
from capstone.workspace_mcp import create_servers

TOOLS=[('media','inspect_source'),('media','get_frame'),('knowledge','search_passages'),('knowledge','get_passage'),
       ('knowledge','list_sources'),('knowledge','read_source'),
       ('rules','check_source_version'),('rules','check_action'),('library','save_source'),('library','move_source'),('library','soft_delete_source')]

@pytest.fixture
def prepared():
    case=fixtures.WorkspaceTests();case.setUp()
    try:
        lib=case.lib;sid,pid=case.indexed();fid=sid+':f0'
        with lib.db() as d:
            d.execute('UPDATE evidence SET text=? WHERE id=?',('Add broccoli to pasta.',pid))
            d.execute('INSERT INTO frames VALUES(?,?,?,?,?,?,?,?)',(fid,sid,0,0,'1',0.,32,32))
        lib.config.update(retrieval_backend='context',retrieval_mode='bm25',retrieval_improvements=False,strict_answerability=False)
        build(lib);cid=lib.collection('Audit target')
        yield lib,sid,pid,fid,cid
    finally:case.tearDown()

def args(name,p):
    lib,sid,pid,fid,cid=p
    return {'inspect_source':{'source_id':sid},'get_frame':{'frame_id':fid},
        'search_passages':{'query':'broccoli','rerank':False},'get_passage':{'passage_id':pid},
        'list_sources':{},'read_source':{'source_id':sid},
        'check_source_version':{'source_id':sid,'source_version':lib.version(sid)},'check_action':{'source_id':sid,'action':'save'},
        'save_source':{'source_id':sid},'move_source':{'source_id':sid,'collection_id':cid},'soft_delete_source':{'source_id':sid}}[name]

@pytest.mark.parametrize('server,name',TOOLS)
def test_tool_success_schema_and_annotation(prepared,server,name):
    async def run():
        async with Client(create_servers(prepared[0])[server]) as client:
            spec=next(t for t in await client.list_tools() if t.name==name)
            assert spec.inputSchema and spec.outputSchema
            assert spec.annotations.readOnlyHint is (server!='library')
            response=await client.call_tool(name,args(name,prepared));data=response.structured_content
            Draft202012Validator(spec.outputSchema).validate(data)
            assert data['ok'] is True
            if name=='search_passages':assert data['data']['passages'][0]['id']==prepared[2] and 'warnings' in data['data']
            if name=='get_frame':assert data['data']['mime']=='image/png' and data['data']['image_base64']
    asyncio.run(run())

@pytest.mark.parametrize('server,name',TOOLS)
def test_tool_fault_returns_structured_error(prepared,server,name):
    lib=prepared[0]
    target={'inspect_source':(lib.index,'source'),'get_frame':(lib.index,'frame_image'),
        'search_passages':(lib,'search_passages'),'get_passage':(lib,'passage'),
        'list_sources':(lib,'list_sources'),'read_source':(lib,'read_source'),
        'check_source_version':(lib,'version'),'check_action':(lib,'entry'),
        'save_source':(lib,'mutate'),'move_source':(lib,'mutate'),'soft_delete_source':(lib,'mutate')}[name]
    arguments=args(name,prepared)
    async def run():
        async with Client(create_servers(lib)[server]) as client:
            spec=next(t for t in await client.list_tools() if t.name==name)
            with patch.object(*target,side_effect=sqlite3.OperationalError('synthetic db failure, not real user data')):
                r=await client.call_tool(name,arguments)
            result=r.structured_content;Draft202012Validator(spec.outputSchema).validate(result)
            assert result['ok'] is False and result['code'] and result['error']
            assert isinstance(result['retryable'],bool)
    asyncio.run(run())

def test_not_found_stale_and_denied_actions(prepared):
    lib,sid,pid,fid,cid=prepared
    async def run():
        servers=create_servers(lib)
        async with Client(servers['rules']) as c:
            r=await c.call_tool('check_source_version',{'source_id':sid,'source_version':'0'*64})
            assert r.structured_content['data']['matches'] is False and r.structured_content['code']=='STALE_SOURCE'
            r=await c.call_tool('check_action',{'source_id':sid,'action':'execute_shell'})
            assert r.structured_content['data']['allowed'] is False
        for server,name in TOOLS:
            if name in ('search_passages','list_sources'):continue
            a=args(name,prepared)
            a['frame_id' if name=='get_frame' else 'passage_id' if name=='get_passage' else 'source_id']='missing'
            async with Client(servers[server]) as c:
                r=await c.call_tool(name,a)
                assert not r.structured_content['ok'] and r.structured_content['code']=='NOT_FOUND'
    asyncio.run(run())

def test_all_four_servers_over_real_http(prepared,tmp_path):
    lib=prepared[0];config=tmp_path/'workspace.json';config.write_text(json.dumps(lib.config));processes=[];ports={}
    env={**os.environ,'CITATION_INDEX_DIR':str(lib.directory),'ROLE2_WORKSPACE_CONFIG':str(config)}
    for k in ('OPENROUTER_API_KEY','GEMINI_API_KEY','GUARD_API_KEY'):env.pop(k,None)
    root=Path(__file__).resolve().parents[1]
    try:
        for name in ('media','knowledge','rules','library'):
            with socket.socket() as sock:sock.bind(('127.0.0.1',0));ports[name]=sock.getsockname()[1]
            processes.append(subprocess.Popen([sys.executable,'-m','capstone.workspace_mcp',name,'--port',str(ports[name])],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        async def run():
            for name in ports:
                for attempt in range(100):
                    try:
                        async with Client(f'http://127.0.0.1:{ports[name]}/mcp') as client:
                            specs=await client.list_tools();assert len(specs)=={'library':3,'knowledge':4,'media':2,'rules':2}[name]
                            # Real successful calls, including all three writes,
                            # operate exclusively on disposable test media.
                            for server,tool in TOOLS:
                                if server!=name:continue
                                r=await client.call_tool(tool,args(tool,prepared));assert r.structured_content['ok']
                            break
                    except (OSError,RuntimeError,ConnectionError):
                        if attempt==99:raise
                        await asyncio.sleep(.1)
        asyncio.run(run())
    finally:
        for p in processes:p.terminate()
        for p in processes:
            try:p.wait(timeout=15)
            except subprocess.TimeoutExpired:p.kill();p.wait()
