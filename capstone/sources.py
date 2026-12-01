"""Saved sources behind the agent tools: Role 2's citation library, or the legacy app store kept for fixtures and older evaluations."""
import hashlib
import json
import os
import app
from . import retrieval
from .security import INJECTION, scrub

SPOKEN={'spoken','provided_text'}


def legacy():return os.environ.get('SOURCE_BACKEND','role2')=='legacy'


def categories():
    if legacy():return list(app.TOPICS)
    from .library_service import Library
    return Library().categories()


def search(query,category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal',rerank=True):
    if legacy():return retrieval.retrieve(query,category,collection_id,after,before,defenses=defenses,modality=modality,rerank=rerank)
    from .role2_handoff import retrieve
    return retrieve(query,category,collection_id,after,before,defenses,modality,rerank)


def passage(passage_id):
    if legacy():return retrieval.get_passage(passage_id)
    from .role2_handoff import get_passage
    return get_passage(passage_id)


def version(source_id):
    if legacy():
        row=app.get_job(source_id)
        return hashlib.sha256(row['recipe'].encode()).hexdigest() if row and row['status']=='approved' else None
    from .role2_handoff import source_version
    return source_version(source_id)


def summary_item(header,summary,defenses=True):
    """A summary is the extraction model's description, not a quote; an unsafe or empty one yields None."""
    summary=(summary or '').strip()
    if not summary or defenses and INJECTION.search(summary):return None
    return {**header,'id':header['source_id']+':summary','text':scrub(summary),'kind':'note_summary',
            'timestamp':'','seconds':None,'timestamp_quality':'not_available'}


def _evidence(filters):
    by_source={}
    for p in retrieval.passages(**filters):
        by_source.setdefault(p['source_id'],[]).append({k:v for k,v in p.items() if not k.startswith('_')})
    return by_source


def _note(sid):return app.normalise_note(json.loads(app.get_job(sid)['recipe']))


def summaries(category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal'):
    """One citable whole-source summary per matching source, newest first."""
    if legacy():
        by_source=_evidence({'category':category,'collection_id':collection_id,'after':after,'before':before,'defenses':defenses,'modality':modality})
        return [summary_item(e[0],_note(sid).get('summary',''),defenses) or e[0] for sid,e in by_source.items()]
    from .role2_handoff import list_sources
    from .library_service import Library
    ready=Library().allowed(category,collection_id,after,before)
    rows=list_sources(category,collection_id,after,before,defenses)['sources']
    # A source without a summary has no safe extracted evidence yet, so there is nothing to cite.
    return [item for r in rows if r['source_id'] in ready and (item:=summary_item(r,r['summary'],defenses))]


def read(source_id,category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal'):
    """A whole source within the scope, or None: summary item, items linked to evidence IDs, and its evidence in time order."""
    if legacy():
        evidence=_evidence({'category':category,'collection_id':collection_id,'after':after,'before':before,'defenses':defenses,'modality':modality}).get(source_id)
        if not evidence:return None
        note=_note(source_id);known={p['id'] for p in evidence}
        safe=lambda text:scrub(text) if not (defenses and INJECTION.search(text)) else ''
        def items(field,text):
            out=[]
            for item in note.get(field,[]):
                value=safe(text(item))
                if value:out.append({'text':value,'evidence':[source_id+':'+e for e in item.get('evidence_ids',[]) if source_id+':'+e in known]})
            return out
        amount=lambda i:'' if i.get('quantity','').strip().lower() in ('','not stated') else ' '+i['quantity'].strip()
        return {'source_id':source_id,'title':evidence[0]['title'],'category':evidence[0]['category'],
                'summary':summary_item(evidence[0],note.get('summary',''),defenses),
                'ingredients':items('ingredients',lambda i:(i.get('name','')+amount(i)).strip()),
                'steps':items('steps',lambda i:i.get('text','')),'key_points':items('key_points',lambda i:i.get('text','')),
                'warnings':[],'evidence':evidence}
    from .role2_handoff import read_source
    from .library_service import Library, LibraryError
    if source_id not in Library().allowed(category,collection_id,after,before):return None
    # Compaction merges adjacent equivalent frame captions; linked evidence and passage IDs are kept.
    try:full=read_source(source_id,defenses,compact=True)
    except LibraryError as ex:
        if ex.code in ('NOT_FOUND','INDEX_INCOMPLETE'):return None
        raise
    evidence=[p for p in full['passages'] if modality!='transcript' or p['kind'] in SPOKEN]
    known={p['id'] for p in evidence}
    linked=lambda item:[pid for pid in item['evidence_ids'] if pid in known]
    amount=lambda q:' '+q.strip() if q.strip() else ''
    header={k:full[k] for k in ('source_id','title','category','saved_at','source_version')}
    return {'source_id':source_id,'title':full['title'],'category':full['category'],
            'summary':summary_item(header,full['summary'],defenses),
            'ingredients':[{'text':(i['name']+amount(i['quantity'])).strip(),'evidence':linked(i)} for i in full['ingredients']],
            'steps':[{'text':i['text'],'evidence':linked(i)} for i in full['steps']],
            'key_points':[{'text':i['text'],'evidence':linked(i)} for i in full['key_points']],
            'warnings':full.get('warnings',[]),'evidence':evidence}
