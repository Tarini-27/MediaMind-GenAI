"""Agent tools on Role 2's whole-source API, with the library replaced by a small fake."""
import pytest
from capstone import graph, library_service, role2_handoff, sources, storage
from capstone.library_service import LibraryError
from capstone.mcp_servers import invoke
from capstone.security import Budget

V1='a'*64
V2='b'*64


def passage(pid,sid,text,kind='spoken'):
    return {'id':pid,'source_id':sid,'title':'Butter garlic chicken','text':text,'kind':kind,'timestamp':'0:05','seconds':5.0,
            'timestamp_quality':'approximate_model_report','category':'food','saved_at':'2026-11-30T19:02:28+00:00',
            'source_version':V1,'media_url':'/media/'+sid}


# Role 2 source IDs are "s_" plus a 64-character digest.
CHICKEN='s_'+'c'*64
HEADERS=[{'source_id':CHICKEN,'title':'Butter garlic chicken','category':'food','saved_at':'2026-11-30T19:02:28+00:00','source_version':V1,
          'summary':'A pan-fried chicken thigh recipe with butter and garlic.'},
         {'source_id':'s_empty','title':'Blank reel','category':'food','saved_at':'2026-11-29T10:00:00+00:00','source_version':V1,'summary':''},
         {'source_id':'s_queued','title':'Still importing','category':'food','saved_at':'2026-11-28T10:00:00+00:00','source_version':V1,'summary':'Pending.'}]
WHOLE={**HEADERS[0],
       'ingredients':[{'name':'chicken thighs','quantity':'500 g','evidence_ids':['e1']},{'name':'garlic','quantity':'','evidence_ids':['e2']}],
       'steps':[{'text':'Sear the thighs skin side down.','evidence_ids':['e3']}],
       'key_points':[{'text':'Rest before slicing.','evidence_ids':['e4']}],'warnings':['Garlic is seen but not spoken.'],'warnings':['Garlic is seen but not spoken.'],
       'passages':[passage('e1',CHICKEN,'Take 500 g chicken thighs.'),passage('e2',CHICKEN,'Add garlic.',kind='visible_text'),
                   passage('e3',CHICKEN,'Sear the thighs skin side down.'),passage('e4',CHICKEN,'A sliced thigh on a board.',kind='visual')]}


class FakeLibrary:
    version=V1
    def categories(self):return ['food','recipe','travel','custom']
    def allowed(self,category='all',collection_id='',after=0,before=0):
        return {h['source_id']:h for h in HEADERS if h['source_id']!='s_queued' and category in ('all',h['category'])}


@pytest.fixture
def role2(monkeypatch):
    monkeypatch.setenv('SOURCE_BACKEND','role2')
    monkeypatch.setattr(library_service,'Library',FakeLibrary)
    monkeypatch.setattr(role2_handoff,'list_sources',lambda category='all',*a,**k:{'sources':[h for h in HEADERS if category in ('all',h['category'])]})
    def read_source(sid,defenses=True,compact=False):
        if sid!=CHICKEN:raise LibraryError('NOT_FOUND','Source not found.')
        assert compact,'Agent reads should use Role 2 compaction.'
        return WHOLE
    monkeypatch.setattr(role2_handoff,'read_source',read_source)
    monkeypatch.setattr(role2_handoff,'get_passage',lambda pid:next((p for p in WHOLE['passages'] if p['id']==pid),None))
    monkeypatch.setattr(role2_handoff,'source_version',lambda sid:FakeLibrary.version if sid==CHICKEN else None)


def call(name,args):return invoke(name,args,Budget(),'single')


def test_listing_gives_one_summary_per_ready_source(role2):
    data=call('list_sources',{'category':'food'})
    assert [p['id'] for p in data['passages']]==[CHICKEN+':summary']
    item=data['passages'][0]
    assert (item['kind'],item['text'],item['source_version'])==('note_summary',HEADERS[0]['summary'],V1)


def test_read_maps_items_to_linked_evidence_and_reports_missing(role2):
    data=call('read_sources',{'source_ids':[CHICKEN,'s_queued','s_unknown']})
    assert data['missing']==['s_queued','s_unknown']
    source=data['sources'][0]
    assert [i['text'] for i in source['ingredients']]==['chicken thighs 500 g','garlic']
    assert [i['evidence'] for i in source['ingredients']+source['steps']+source['key_points']]==[['e1'],['e2'],['e3'],['e4']]
    assert [p['id'] for p in data['passages']]==[CHICKEN+':summary','e1','e2','e3','e4']
    assert source['warnings']==['Garlic is seen but not spoken.']
    assert source['warnings']==['Garlic is seen but not spoken.']


def test_transcript_reads_keep_only_spoken_evidence(role2):
    source=call('read_sources',{'source_ids':[CHICKEN],'modality':'transcript'})['sources'][0]
    assert [i['evidence'] for i in source['ingredients']]==[['e1'],[]]
    assert source['key_points'][0]['evidence']==[]


def test_a_long_video_keeps_its_speech_when_the_read_is_capped(role2,monkeypatch):
    import capstone.mcp_servers as servers
    frames=[passage(f'v{i}',CHICKEN,f'Frame {i} of the pan.',kind='visual') for i in range(6)]
    speech=[passage('s1',CHICKEN,'Add the chicken.'),passage('t1',CHICKEN,'add the  chicken.',kind='visible_text'),passage('s2',CHICKEN,'Finish with parsley.')]
    whole={**WHOLE,'ingredients':[],'steps':[],'key_points':[{'text':'Frame 5 of the pan.','evidence_ids':['v5']}],'passages':frames+speech}
    monkeypatch.setattr(role2_handoff,'read_source',lambda sid,defenses=True,compact=False:whole)
    monkeypatch.setattr(servers,'PER_SOURCE',3);monkeypatch.setattr(servers,'EVIDENCE_BUDGET',3)
    data=call('read_sources',{'source_ids':[CHICKEN]})
    assert [p['id'] for p in data['passages']]==[CHICKEN+':summary','v5','s1','s2']
    assert data['sources'][0]['evidence_truncated']


def test_role2_search_error_codes_reach_the_agent(role2,monkeypatch):
    def unavailable(*a,**k):raise LibraryError('RERANK_UNAVAILABLE','Model reranking failed. Check the OpenRouter connection and retry.',True)
    monkeypatch.setattr(role2_handoff,'retrieve',unavailable)
    budget=Budget()
    with pytest.raises(ValueError,match='reranking failed'):invoke('search_passages',{'query':'chicken'},budget,'single')
    assert budget.trace[-1]['error']=='RERANK_UNAVAILABLE'


def test_read_passages_reach_the_model_without_repeating_their_source(role2):
    read=graph.for_model(call('read_sources',{'source_ids':[CHICKEN]}))
    assert read['sources'][0]['title']=='Butter garlic chicken'
    assert all('source_id' not in p and 'title' not in p for p in read['passages'])
    listed=graph.for_model(call('list_sources',{}))
    assert listed['passages'][0]['source_id']==CHICKEN and listed['passages'][0]['title']


def test_single_agent_answers_from_list_and_read_when_search_fails(role2,monkeypatch,tmp_path):
    import uuid
    import app
    from unittest.mock import patch
    from test_evaluation import scripted
    def unavailable(*a,**k):raise LibraryError('RERANK_UNAVAILABLE','Model reranking failed.',True)
    monkeypatch.setattr(role2_handoff,'retrieve',unavailable)
    monkeypatch.setattr(app,'DATA',tmp_path);monkeypatch.setenv('GUARD_MODEL','');storage.init()
    seen=[]
    def respond(system,payload):
        obs=payload['observations'];seen.append(obs)
        if not obs:return {'tool':'search_passages','arguments':{'query':'chicken amount'}}
        if not any('total_sources' in o for o in obs):return {'tool':'list_sources','arguments':{'category':'food'}}
        if not any('sources' in o for o in obs):return {'tool':'read_sources','arguments':{'source_ids':[CHICKEN]}}
        return {'claims':[{'text':'Take 500 g chicken thighs.','passage_ids':['e1']}],'unknowns':[]}
    ctx=graph.context('test-not-a-real-key','test/model','openrouter')
    try:
        with patch('capstone.models.urllib.request.urlopen',scripted(respond)):
            result=list(graph.run_events(uuid.uuid4().hex,'How much chicken?',ctx,filters={},mode='single'))[-1]
    finally:graph.close_graph()
    assert seen[1]==[{'error':graph.SEARCH_FAILED+' (RERANK_UNAVAILABLE)'}]
    assert [c['verification'] for c in result['answer']['claims']]==['exact_source_quote']


def test_prompt_offers_the_library_categories(role2):
    assert 'one of food, recipe, travel, custom.' in graph.tool_choice()


def test_publish_checks_a_summary_citation_against_its_source_version(role2):
    summary=call('list_sources',{})['passages'][0]
    note={'title':'Chicken','claims':[{'text':'A chicken recipe.','citations':[summary,WHOLE['passages'][0]]}],'unknowns':[]}
    storage.init()
    assert storage.publish('run-1',note,storage.digest(note))['published']
    FakeLibrary.version=V2
    try:
        with pytest.raises(ValueError,match='Source changed'):storage.publish('run-2',note,storage.digest(note))
    finally:FakeLibrary.version=V1


def test_ambiguity_check_reads_titles_from_role2(role2):
    assert sources.summaries()[0]['title']=='Butter garlic chicken'
