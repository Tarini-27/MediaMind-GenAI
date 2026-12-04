"""Integrated API/agent schema contract and portability regressions."""
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from mediamind.api.app import api
from mediamind.api import library as workspace
from mediamind.agents import role2_handoff, sources
from mediamind.library.category_schemas import grounded_values,normalize,fingerprint
from mediamind.library.library_service import Library,LibraryError
from mediamind.library.source_documents import build,tables
from mediamind.agents.mcp_servers import invoke
from mediamind.security.policy import Budget
from tests_team.test_source_documents import prepared,store,model_payload


def extracted_custom(lib):
    schema={'fields':[{'name':'place','required':True},{'name':'visible_places','type':'text_list'},
                      {'name':'duration','type':'number','required':True}]}
    lib.add_category('trips',schema)
    with lib.db() as db:
        db.execute("UPDATE workspace_sources SET category='trips' WHERE source_id='travel'")
        db.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?)',('travel:2','travel','ocr',2,3,'Osaka','test','{}'))
    response={'is_recipe':False,'title':'Kyoto trip','title_evidence_ids':['E1'],
              'summary':'Visit Kyoto in April.','summary_evidence_ids':['E1'],'ingredients':[],
              'steps':[],'key_points':[{'evidence_ids':['E1']}],
              'category_fields':{'place':{'value':'Kyoto','evidence_ids':['E1']},
                  'visible_places':{'value':['Osaka'],'evidence_ids':['E2']},
                  'duration':{'value':None,'evidence_ids':[]}}}
    with patch('mediamind.library.source_documents.OpenRouter.request',return_value={'output_text':json.dumps(response)}):
        assert build(lib,'travel','TEST_KEY')['method']=='model'
    return lib.category_schema('trips')


def test_no_key_upgrade_preserves_previous_model_document(prepared):
    store(prepared,model_payload())
    with prepared.db() as db:before=dict(db.execute('SELECT * FROM source_documents').fetchone())
    with patch('mediamind.library.source_documents.OpenRouter.request',side_effect=AssertionError('No key should make no calls')):
        assert build(prepared,'recipe')['category_upgrade_required'] is True
    with prepared.db() as db:after=dict(db.execute('SELECT * FROM source_documents').fetchone())
    assert before==after and prepared.read_source('recipe')['ingredients']


def test_schema_fields_reach_api_python_and_mcp_without_new_model_calls(prepared,monkeypatch):
    schema=extracted_custom(prepared)
    monkeypatch.setenv('CITATION_INDEX_DIR',str(prepared.directory))
    with patch.object(workspace,'library',return_value=prepared),patch('mediamind.library.source_documents.OpenRouter.request',side_effect=AssertionError('Read called model')):
        client=TestClient(api)
        result=client.get('/api/sources/travel/document')
        assert result.status_code==200
        doc=result.json()
        assert doc['category_schema']==schema
        assert doc['category_fields']['place']=={'value':'Kyoto','evidence_ids':['travel:1']}
        assert role2_handoff.category_schemas()['trips']==schema
        assert role2_handoff.read_source('travel')['category_fields']==doc['category_fields']
        data=invoke('read_sources',{'source_ids':['travel']},Budget(),'single')
    item=data['sources'][0]
    assert item['category_fields']['place']=={'value':'Kyoto','evidence':['travel:1']}
    assert item['category_fields']['visible_places']['value']==['Osaka']
    cited={p['id'] for p in data['passages']}
    assert all(set(v['evidence'])<=cited for v in item['category_fields'].values())
    assert any('duration' in warning for warning in item['warnings'])


def test_transcript_reads_hide_fields_with_visual_only_evidence(prepared,monkeypatch):
    extracted_custom(prepared);monkeypatch.setenv('CITATION_INDEX_DIR',str(prepared.directory))
    data=invoke('read_sources',{'source_ids':['travel'],'modality':'transcript'},Budget(),'single')
    assert 'place' in data['sources'][0]['category_fields']
    assert 'visible_places' not in data['sources'][0]['category_fields']
    assert all(p['kind'] in ('spoken','provided_text','note_summary') for p in data['passages'])


@pytest.mark.parametrize('value,text,expected',[
    (2.,'2 days',True),(2.,'2.0 days',True),(2,'2.5 days',False),
    (2,'20 days',False),(2,'2,000 days',False),(2000,'2,000 days',True),
    (0.5,'0.5 hours',True),(0.5,'.5 hours',True),(-2,'-2 degrees',True),
    (2,'-2 degrees',False),(float('nan'),'NaN',False),(float('inf'),'Infinity',False),
])
def test_numeric_grounding_matches_whole_numbers(value,text,expected):
    schema=normalize({'fields':[{'name':'duration','type':'number'}]})
    values={'duration':{'value':value,'evidence_ids':['e']}}
    result,_=grounded_values(schema,values,[{'id':'e','text':text,'kind':'speech','details':'{}'}])
    assert ('duration' in result)==expected


def test_category_creation_race_cannot_overwrite_definition(prepared):
    schemas=[{'fields':[{'name':'first'}]},{'fields':[{'name':'second'}]}]
    def create(schema):
        try:prepared.add_category('concurrent',schema);return True
        except LibraryError:return False
    with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(create,schemas))
    assert sorted(outcomes)==[False,True]
    assert prepared.category_schema('concurrent')==normalize(schemas[outcomes.index(True)])


def test_legacy_category_cannot_be_redefined_and_defaults_are_independent(prepared):
    with prepared.db() as db:db.execute("INSERT INTO workspace_categories VALUES('legacy')")
    with pytest.raises(LibraryError):prepared.add_category('legacy',{'fields':[{'name':'new'}]})
    schema=prepared.category_schema('travel');schema['fields'].clear()
    assert prepared.category_schema('travel')['fields']


def test_schema_fingerprint_change_invalidates_fields_but_keeps_recipe(prepared):
    extracted_custom(prepared)
    with prepared.db() as db:
        changed=normalize({'fields':[{'name':'place','description':'Changed meaning'}]})
        db.execute('UPDATE workspace_category_schemas SET payload=? WHERE name=?',(json.dumps(changed),'trips'))
    data=prepared.read_source('travel')
    assert data['category_fields']=={} and data['category_schema']==changed
    assert any('not extracted' in w for w in data['warnings'])


def test_legacy_sqlite_schema_migrates_idempotently(tmp_path):
    prepared=Library(tmp_path)
    with prepared.db() as db:db.execute('DROP TABLE workspace_category_schemas')
    first=Library(tmp_path);first.add_category('unicode category कला',{'fields':[{'name':'artist','description':'कलाकार'}]})
    second=Library(tmp_path)
    assert second.category_schema('unicode category कला')['fields'][0]['description']=='कलाकार'
