"""Synthetic sources written straight into a Role 2 library: no media, model or network calls.

Tests and offline evaluation runs use these instead of extracted videos. They exercise Role 2's real
store, keyword search, whole-source documents and versioning, but not extraction, embeddings or reranking.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import time
from mediamind.library.library_service import Library

# Keyword-only search: synthetic sources have no embeddings or context chunks.
CONFIG={'retrieval_mode':'bm25','max_results_per_source':3}
# Passage kinds as the agent sees them, mapped to the kinds Role 2 stores.
STORED_KIND={'spoken':'speech','visible_text':'ocr','visual':'visual','provided_text':'provided_text'}

SAMPLES=[
    {'title':'Pan paneer & peppers','category':'food','summary':'A pan-cooked paneer and capsicum dinner with curd and cumin.',
     'evidence':['Paneer | 200 g','Capsicum | 1','Curd | 2 tbsp','Cumin | Not stated','Mix paneer with curd and cumin.','Slice the capsicum.',
                 'Cook everything in a pan until the capsicum softens.','No oven is needed; use a pan.',
                 'Cooking duration and cumin quantity are not stated. Nutrition has not been measured.'],
     'ingredients':[('Paneer','200 g','E1'),('Capsicum','1','E2'),('Curd','2 tbsp','E3'),('Cumin','Not stated','E4')],
     'steps':['E5','E6','E7'],'key_points':['E8']},
    {'title':'Besan breakfast chilla','category':'food','summary':'A besan and onion breakfast chilla cooked on a pan.',
     'evidence':['Besan | 1 cup','Water | Not stated','Onion | 1 small','Mix besan with water to make a pourable batter.','Stir in the chopped onion.',
                 'Spread the batter on a pan and cook both sides.','No oven is needed.','Water quantity and cooking time are not stated.'],
     'ingredients':[('Besan','1 cup','E1'),('Water','Not stated','E2'),('Onion','1 small','E3')],
     'steps':['E4','E5','E6'],'key_points':['E7']},
    {'title':'Baked apple oats','category':'food','summary':'Oats, milk and apple baked in the oven for breakfast.',
     'evidence':['Oats | 1 cup','Milk | 1 cup','Apple | 1','Mix oats and milk in a baking dish.','Add the chopped apple.',
                 'Bake for 20 minutes at 180 C.','Oven required.','Serving count is not stated.'],
     'ingredients':[('Oats','1 cup','E1'),('Milk','1 cup','E2'),('Apple','1','E3')],
     'steps':['E4','E5','E6'],'key_points':['E7']},
]


def seconds(stamp):
    parts=str(stamp or '').split(':')
    try:return sum(float(x)*60**i for i,x in enumerate(reversed(parts)))
    except ValueError:return None


def add_source(lib,title,category,evidence,summary='',ingredients=(),steps=(),key_points=(),saved=None,key=''):
    """Evidence items are quotes, or dicts with id, quote, kind and timestamp. Items cite evidence by local ID such as E1."""
    sid='s_'+hashlib.sha256((key or title+category).encode()).hexdigest()
    rows=[]
    for i,e in enumerate(evidence):
        e=e if isinstance(e,dict) else {'id':f'E{i+1}','quote':e,'kind':'provided_text'}
        start=seconds(e.get('timestamp'))
        rows.append((sid+':'+e['id'],sid,STORED_KIND[e.get('kind','provided_text')],start if start is not None else i*2.,(start if start is not None else i*2.)+1,e['quote'],'fixture','{}'))
    pid=lambda local:sid+':'+local
    first=[rows[0][0]] if rows else []
    document={'is_recipe':bool(ingredients),'title':title,'title_evidence_ids':first,'summary':summary,'summary_evidence_ids':first,
              'ingredients':[{'name':n,'quantity':q,'evidence_ids':[pid(e)]} for n,q,e in ingredients],
              'steps':[{'text':next(r[5] for r in rows if r[0]==pid(e)),'evidence_ids':[pid(e)]} for e in steps],
              'key_points':[{'text':next(r[5] for r in rows if r[0]==pid(e)),'evidence_ids':[pid(e)]} for e in key_points]}
    from mediamind.library.source_documents import tables
    tables(lib)
    with lib.db() as db:
        db.execute('INSERT OR REPLACE INTO sources VALUES(?,?,?,?)',(sid,sid+'.txt',hashlib.sha256(json.dumps(rows).encode()).hexdigest(),
            json.dumps({'media_type':'text','original_filename':title+'.txt'})))
        db.execute('INSERT OR REPLACE INTO workspace_sources(source_id,title,category,saved,status) VALUES(?,?,?,?,?)',
            (sid,title,category,saved or time.time(),'ready'))
        db.executemany('INSERT OR REPLACE INTO evidence VALUES(?,?,?,?,?,?,?,?)',rows)
    version=lib.version(sid)
    with lib.db() as db:
        db.execute('INSERT OR REPLACE INTO source_documents VALUES(?,?,?,?,?,?)',(sid,version,json.dumps(document),'model','fixture',0))
    return sid


def load_samples(lib):
    """The three sample recipes, oldest first, saved one second apart so listings have a stable order."""
    now=time.time()
    return [add_source(lib,s['title'],s['category'],s['evidence'],s['summary'],s['ingredients'],s['steps'],s['key_points'],saved=now+i)
            for i,s in enumerate(SAMPLES)]


def set_document(lib,sid,**changes):
    """Edit a stored source document in place, as a new extraction would."""
    with lib.db() as db:
        row=db.execute('SELECT payload FROM source_documents WHERE source_id=?',(sid,)).fetchone()
        db.execute('UPDATE source_documents SET payload=? WHERE source_id=?',(json.dumps({**json.loads(row['payload']),**changes}),sid))
    if 'title' in changes:
        with lib.db() as db:db.execute('UPDATE workspace_sources SET title=? WHERE source_id=?',(changes['title'],sid))


@contextmanager
def isolated_library(directory):
    """Point every Library() at an empty library in this directory with offline keyword search, then restore."""
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    config=directory/'workspace.json';config.write_text(json.dumps(CONFIG))
    saved={k:os.environ.get(k) for k in ('CITATION_INDEX_DIR','ROLE2_WORKSPACE_CONFIG')}
    os.environ.update(CITATION_INDEX_DIR=str(directory),ROLE2_WORKSPACE_CONFIG=str(config))
    try:yield Library(directory)
    finally:
        for k,v in saved.items():
            if v is None:os.environ.pop(k,None)
            else:os.environ[k]=v
