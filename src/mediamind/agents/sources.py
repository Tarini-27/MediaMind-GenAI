"""Agent views over Role 2's sources: citable summaries and scoped whole-source reads. Library access goes through role2_handoff."""
from mediamind.agents import role2_handoff
from mediamind.library.library_service import LibraryError
from mediamind.security.policy import INJECTION, scrub

SPOKEN={'spoken','provided_text'}


def summary_item(header,summary,defenses=True):
    """A summary is the extraction model's description, not a quote; an unsafe or empty one yields None."""
    summary=(summary or '').strip()
    if not summary or defenses and INJECTION.search(summary):return None
    return {**header,'id':header['source_id']+':summary','text':scrub(summary),'kind':'note_summary',
            'timestamp':'','seconds':None,'timestamp_quality':'not_available'}


def summaries(category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal'):
    """One citable whole-source summary per matching source, newest first."""
    ready=role2_handoff.allowed(category,collection_id,after,before)
    rows=role2_handoff.list_sources(category,collection_id,after,before,defenses)['sources']
    # A source without a summary has no safe extracted evidence yet, so there is nothing to cite.
    return [item for r in rows if r['source_id'] in ready and (item:=summary_item(r,r['summary'],defenses))]


def read(source_id,category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal'):
    """A whole source within the scope, or None: summary item, items linked to evidence IDs, and its evidence in time order."""
    if source_id not in role2_handoff.allowed(category,collection_id,after,before):return None
    # Compaction merges adjacent equivalent frame captions; linked evidence and passage IDs are kept.
    try:full=role2_handoff.read_source(source_id,defenses,compact=True)
    except LibraryError as ex:
        if ex.code in ('NOT_FOUND','INDEX_INCOMPLETE'):return None
        raise
    evidence=[p for p in full['passages'] if modality!='transcript' or p['kind'] in SPOKEN]
    known={p['id'] for p in evidence}
    linked=lambda item:[pid for pid in item['evidence_ids'] if pid in known]
    amount=lambda q:' '+q.strip() if q.strip() else ''
    category_fields={name:{'value':item['value'],'evidence':linked(item)}
                     for name,item in full.get('category_fields',{}).items()
                     if linked(item) and len(linked(item))==len(item['evidence_ids'])}
    header={k:full[k] for k in ('source_id','title','category','saved_at','source_version')}
    return {'source_id':source_id,'title':full['title'],'category':full['category'],
            'summary':summary_item(header,full['summary'],defenses),
            'ingredients':[{'text':(i['name']+amount(i['quantity'])).strip(),'evidence':linked(i)} for i in full['ingredients']],
            'steps':[{'text':i['text'],'evidence':linked(i)} for i in full['steps']],
            'key_points':[{'text':i['text'],'evidence':linked(i)} for i in full['key_points']],
            'category_schema':full.get('category_schema',{}),'category_fields':category_fields,
            'warnings':full.get('warnings',[]),'evidence':evidence}
