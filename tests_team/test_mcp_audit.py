"""Every project MCP read tool: typed result, read-only annotation and structured failures."""
import asyncio,json,sqlite3
from unittest.mock import patch
import pytest
from fastmcp import Client
from jsonschema import Draft202012Validator
from tests_team import test_workspace as fixtures
from mediamind.library.citation_search import CitationIndex
from mediamind.library.context_chunks import build
from mediamind.library.library_service import Library
from mediamind.agents.mcp_servers import SERVERS,TOOLS_MAP,invoke
from mediamind.security.policy import PERMISSIONS,Budget

READ_TOOLS=[name for name,server in TOOLS_MAP.items() if server!='actions']
INSPECTION=('inspect_source','get_frame','check_source_version')

@pytest.fixture
def prepared(monkeypatch,tmp_path):
    case=fixtures.WorkspaceTests();case.setUp()
    try:
        lib=case.lib;sid,pid=case.indexed();fid=sid+':f0'
        with lib.db() as d:
            d.execute('UPDATE evidence SET text=? WHERE id=?',('Add broccoli to pasta.',pid))
            d.execute('INSERT INTO frames VALUES(?,?,?,?,?,?,?,?)',(fid,sid,0,0,'1',0.,32,32))
        lib.config.update(retrieval_backend='context',retrieval_mode='bm25',strict_answerability=False)
        build(lib)
        config=tmp_path/'workspace.json';config.write_text(json.dumps(lib.config))
        monkeypatch.setenv('CITATION_INDEX_DIR',str(lib.directory));monkeypatch.setenv('ROLE2_WORKSPACE_CONFIG',str(config))
        yield lib,sid,pid,fid
    finally:case.tearDown()

def args(name,p):
    lib,sid,pid,fid=p
    return {'search_passages':lambda:{'query':'broccoli','rerank':False},'list_sources':dict,'read_sources':lambda:{'source_ids':[sid]},
        'get_passage':lambda:{'passage_id':pid},'inspect_source':lambda:{'source_id':sid},'get_frame':lambda:{'frame_id':fid},
        'check_source_version':lambda:{'source_id':sid,'source_version':lib.version(sid)},
        'verify_claims':lambda:{'claims':[{'text':'Add broccoli to pasta.','passage_ids':[pid]}],'allowed':[lib.passage(pid).model_dump()]}}[name]()

async def call(name,arguments):
    async with Client(SERVERS[TOOLS_MAP[name]]) as client:
        spec=next(t for t in await client.list_tools() if t.name==name)
        result=(await client.call_tool(name,arguments)).structured_content
    Draft202012Validator(spec.outputSchema).validate(result)
    return spec,result

@pytest.mark.parametrize('name',READ_TOOLS)
def test_tool_success_schema_and_annotation(prepared,name):
    spec,result=asyncio.run(call(name,args(name,prepared)))
    assert spec.inputSchema and spec.annotations.readOnlyHint
    assert result['ok'] is True,result
    if name=='search_passages':assert result['data']['passages'][0]['id']==prepared[2]
    if name=='inspect_source':assert result['data']['source']['id']==prepared[1] and result['data']['source_version']
    if name=='get_frame':assert result['data']['mime']=='image/png' and result['data']['image_base64']
    if name=='check_source_version':assert result['data']['matches'] is True and result['code']==''

FAULTS={'search_passages':(Library,'search_passages'),'list_sources':(Library,'allowed'),'read_sources':(Library,'allowed'),
        'get_passage':(Library,'passage'),'inspect_source':(Library,'entry'),'get_frame':(CitationIndex,'evidence'),
        'check_source_version':(Library,'entry')}

@pytest.mark.parametrize('name',FAULTS)
def test_storage_fault_returns_structured_retryable_error(prepared,name):
    arguments=args(name,prepared)
    with patch.object(*FAULTS[name],side_effect=sqlite3.OperationalError('synthetic db failure, not real user data')):
        spec,result=asyncio.run(call(name,arguments))
    assert (result['ok'],result['code'],result['retryable'])==(False,'STORAGE_UNAVAILABLE',True)
    assert 'synthetic' not in result['error']

def test_missing_removed_and_stale_sources(prepared):
    lib,sid,pid,fid=prepared
    stale=asyncio.run(call('check_source_version',{'source_id':sid,'source_version':'0'*64}))[1]
    assert stale['ok'] and stale['data']['matches'] is False and stale['code']=='STALE_SOURCE'
    for name,arguments in (('get_passage',{'passage_id':'missing'}),('inspect_source',{'source_id':'missing'}),
                           ('get_frame',{'frame_id':'missing'}),('check_source_version',{'source_id':'missing','source_version':'0'*64})):
        result=asyncio.run(call(name,arguments))[1]
        assert (result['ok'],result['code'],result['retryable'])==(False,'NOT_FOUND',False),name
    lib.mutate(sid,'soft_delete')
    for name in ('inspect_source','get_frame'):
        assert asyncio.run(call(name,args(name,prepared)))[1]['code']=='NOT_FOUND',name

def test_an_unreproducible_frame_is_reported_not_raised(prepared):
    lib,sid,pid,fid=prepared
    (lib.media/lib.index.source(sid)['filename']).write_bytes(b'changed original')
    result=asyncio.run(call('get_frame',{'frame_id':fid}))[1]
    assert (result['ok'],result['code'])==(False,'FRAME_NOT_AVAILABLE')

def test_agents_cannot_call_the_inspection_tools(prepared):
    for agent in PERMISSIONS:
        for name in INSPECTION:
            with pytest.raises(ValueError,match='not permitted'):invoke(name,args(name,prepared),Budget(),agent)
