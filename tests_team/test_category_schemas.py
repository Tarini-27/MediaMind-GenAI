"""Schema persistence, grounded extraction, invalid input and legacy records."""
import json
from unittest.mock import patch
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from mediamind.library.category_schemas import BUILTINS, normalize, extraction_model, grounded_values
from mediamind.library.library_service import Library, LibraryError
from mediamind.library.source_contract import Extraction, WholeSource
from mediamind.library.source_documents import build, load, records
from mediamind.api import library as web
from mediamind.api.app import api
from tests_team.test_source_documents import prepared

@pytest.mark.parametrize('category', list(BUILTINS))
def test_builtin_schemas_compile_and_are_distinct(category):
    definition=BUILTINS[category]
    model=extraction_model(Extraction,definition)
    spec=model.model_json_schema()
    assert spec['additionalProperties'] is False
    assert 'category_fields' in spec['required']
    assert definition['fields']
    assert len({json.dumps(v,sort_keys=True) for v in BUILTINS.values()})==6

@pytest.mark.parametrize('schema',[
    {'fields':[]}, {'fields':[{'name':'Bad name'}]},
    {'fields':[{'name':'x','type':'script'}]},
    {'fields':[{'name':'x'},{'name':'x'}]},
    {'fields':[{'name':'model_dump'}]},
    {'fields':[{'name':'x','required':'yes'}]},
    {'fields':[{'name':'x','extra':'invalid'}]},
    {'fields':[{'name':'x'+str(i)} for i in range(21)]},
])
def test_invalid_schema_is_rejected_without_creating_category(tmp_path,schema):
    lib=Library(tmp_path)
    with pytest.raises(LibraryError):lib.add_category('crafts',schema)
    assert 'crafts' not in lib.categories()


def test_api_persists_custom_schema_and_rejects_overwrite(prepared):
    lib=prepared
    definition={'fields':[{'name':'materials','type':'text_list','required':True}]}
    with patch.object(web,'library',return_value=lib):
        client=TestClient(api);headers={'X-App-Request':'1'}
        response=client.post('/api/categories',json={'name':' Crafts ','schema':definition},headers=headers)
        assert response.status_code==200,response.text
        assert response.json()['schema']==normalize(definition)
        assert client.get('/api/categories/schemas').json()['crafts']==normalize(definition)
        assert client.post('/api/categories',json={'name':'crafts','schema':definition},headers=headers).status_code==400
        assert client.post('/api/categories',json={'name':'travel','schema':definition},headers=headers).status_code==400
        assert client.post('/api/categories',json={'name':'broken','schema':{'fields':[]}},headers=headers).status_code==400
    assert Library(lib.directory).category_schema('crafts')==normalize(definition)
    lib.add_category('legacy category')
    assert lib.category_schema('legacy category')==BUILTINS['other']
    lib.add_category('food')
    assert lib.category_schema('food')==BUILTINS['food']


def test_custom_extraction_guides_provider_persists_and_reads_without_calls(prepared):
    lib=prepared
    lib.add_category('trips',{'fields':[{'name':'destination','required':True},{'name':'budget','type':'number','required':True}]})
    with lib.db() as db:db.execute("UPDATE workspace_sources SET category='trips' WHERE source_id='travel'")
    response={'is_recipe':False,'title':'Kyoto trip','title_evidence_ids':['E1'],
              'summary':'Visit Kyoto in April.','summary_evidence_ids':['E1'],
              'ingredients':[],'steps':[],'key_points':[{'evidence_ids':['E1']}],
              'category_fields':{'destination':{'value':'Kyoto','evidence_ids':['E1']},
                                 'budget':{'value':None,'evidence_ids':[]}}}
    with patch('mediamind.library.source_documents.OpenRouter.request',return_value={'output_text':json.dumps(response)}) as request:
        assert build(lib,'travel','TEST_KEY')['method']=='model'
        assert build(lib,'travel','TEST_KEY')['cached']
        sent=request.call_args.args[1]
        assert 'category_fields' in sent['text']['format']['schema']['properties']
        assert request.call_count==1
    with patch('mediamind.library.source_documents.OpenRouter.request',side_effect=AssertionError('Read called provider')):
        result=Library(lib.directory).read_source('travel',compact=True)
        WholeSource.model_validate(result)
        assert result['category_fields']=={'destination':{'value':'Kyoto','evidence_ids':['travel:1']}}
        assert any('budget' in warning for warning in result['warnings'])
        assert result['category_schema']==lib.category_schema('trips')


def test_grounding_rejects_wrong_types_foreign_ids_hallucinations_and_extra_fields(prepared):
    schema=normalize({'fields':[{'name':'place','required':True},{'name':'count','type':'integer'},
                              {'name':'places','type':'text_list'}]})
    values={'place':{'value':'Tokyo','evidence_ids':['travel:1']},
            'count':{'value':True,'evidence_ids':['travel:1']},
            'places':{'value':['Kyoto','Tokyo'],'evidence_ids':['travel:1']},
            'unexpected':{'value':'Kyoto','evidence_ids':['travel:1']}}
    checked,warnings=grounded_values(schema,values,records(prepared,'travel'))
    assert checked=={'places':{'value':['Kyoto'],'evidence_ids':['travel:1']}} and warnings
    values['place']={'value':'Kyoto','evidence_ids':['recipe:1']}
    assert 'place' not in grounded_values(schema,values,records(prepared,'travel'))[0]
    values['place']={'value':'Kyoto','evidence_ids':['travel:1']}
    assert grounded_values(schema,values,records(prepared,'travel'))[0]['place']['value']=='Kyoto'


def test_old_records_read_and_rebuild_with_new_schema(prepared):
    from tests_team.test_source_documents import store,model_payload
    store(prepared,model_payload())
    legacy=prepared.read_source('recipe')
    assert legacy['ingredients'] and legacy['category_fields']=={}
    assert any('not extracted' in warning for warning in legacy['warnings'])
    with patch('mediamind.library.source_documents.OpenRouter.request',side_effect=OSError('offline')):
        outcome=build(prepared,'recipe','TEST_KEY')
    assert outcome['method']=='model' and outcome['category_upgrade_failed'] is True
    assert prepared.read_source('recipe')['ingredients']
    assert prepared.read_source('recipe')['category_fields']=={}


def test_runtime_model_rejects_wrong_custom_value_type():
    model=extraction_model(Extraction,normalize({'fields':[{'name':'count','type':'integer'}]}))
    from tests_team.test_source_documents import model_payload
    payload=model_payload()
    for f in ('steps','key_points'):payload[f]=[{'evidence_ids':['E1']}]
    payload['category_fields']={'count':{'value':'three','evidence_ids':['E1']}}
    with pytest.raises(ValidationError):model.model_validate(payload)


@pytest.mark.parametrize('category',list(BUILTINS))
def test_every_builtin_extracts_fields_from_evidence(prepared,category):
    lib=prepared
    with lib.db() as db:db.execute("UPDATE workspace_sources SET category=? WHERE source_id='travel'",(category,))
    schema=lib.category_schema(category);first=schema['fields'][0]
    values={f['name']:{'value':None,'evidence_ids':[]} for f in schema['fields']}
    values[first['name']]={'value':'Kyoto','evidence_ids':['E1']}
    response={'is_recipe':False,'title':'Kyoto','title_evidence_ids':['E1'],
              'summary':'Visit Kyoto in April.','summary_evidence_ids':['E1'],
              'ingredients':[],'steps':[],'key_points':[{'evidence_ids':['E1']}], 'category_fields':values}
    with patch('mediamind.library.source_documents.OpenRouter.request',return_value={'output_text':json.dumps(response)}):
        assert build(lib,'travel','TEST_KEY')['method']=='model'
    assert lib.read_source('travel')['category_fields'][first['name']]['value']=='Kyoto'


def test_all_custom_types_and_null_unknowns_are_validated():
    fields=[{'name':name,'type':kind} for name,kind in [('text','text'),('number','number'),
            ('count','integer'),('enabled','boolean'),('items','text_list')]]
    schema=normalize({'fields':fields})
    values=dict(zip(['text','number','count','enabled','items'],['Kyoto',2.5,3,False,['Kyoto','April']]))
    items={name:{'value':value,'evidence_ids':['p1']} for name,value in values.items()}
    rows=[{'id':'p1','kind':'speech','text':'Kyoto April 2.5 3 false','details':'{}'}]
    checked,warnings=grounded_values(schema,items,rows)
    assert len(checked)==5 and not warnings


def test_provider_schema_refs_have_no_sibling_keywords():
    schema=normalize({'fields':[{'name':'place','description':'Place explicitly named in the source'}]})
    spec=extraction_model(Extraction,schema).model_json_schema()
    def check(node):
        if isinstance(node,dict):
            if '$ref' in node:assert set(node)=={'$ref'}
            for value in node.values():check(value)
        elif isinstance(node,list):
            for value in node:check(value)
    check(spec)
    assert spec['$defs']['Value_place']['description']=='Place explicitly named in the source'
