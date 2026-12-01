"""Parent chunks for retrieval, original child passages for exact citations.

All indexes are derived: raw evidence, IDs and source versions remain unchanged.
"""
import hashlib,json,re
from collections import Counter
import numpy as np
from .citation_search import TEXT_MODEL,content_tokens
from .provider import OpenRouter,Config

CLOUD='openai/text-embedding-3-small'
VERSION='context-v1'

def tables(lib):
    with lib.db() as d:d.executescript('''
    CREATE TABLE IF NOT EXISTS rag_chunks(id TEXT PRIMARY KEY,source_id TEXT,kind TEXT,start REAL,end REAL,text TEXT,members TEXT,source_version TEXT);
    CREATE TABLE IF NOT EXISTS chunk_vectors(chunk_id TEXT,model TEXT,dimensions INTEGER,vector BLOB,PRIMARY KEY(chunk_id,model));
    CREATE TABLE IF NOT EXISTS retrieval_query_vectors(query_hash TEXT,model TEXT,dimensions INTEGER,vector BLOB,PRIMARY KEY(query_hash,model));
    ''')

def build(lib,source_ids=None):
    tables(lib);count=0
    for sid in (source_ids if source_ids is not None else lib.allowed()):
        version=lib.version(sid)
        with lib.db() as d:rows=[dict(r) for r in d.execute('SELECT * FROM evidence WHERE source_id=? ORDER BY start,id',(sid,))]
        chunks=[]
        for kind in ('speech','ocr','visual','provided_text'):
            items=[r for r in rows if r['kind']==kind];i=0
            duration={'speech':12,'ocr':4,'visual':3,'provided_text':12}[kind]
            while i<len(items):
                group=[];words=0;j=i
                while j<len(items):
                    r=items[j]
                    if group and (r['start']-group[0]['start']>duration or r['start']-group[-1]['end']>4 or words+len(r['text'].split())>100):break
                    group.append(r);words+=len(r['text'].split());j+=1
                texts=[]
                for r in group:
                    # Remove repeated adjacent subtitle/caption strings, retaining
                    # every underlying citation ID in the membership table.
                    if not texts or texts[-1]!=r['text']:texts.append(r['text'])
                text=' '.join(texts);ids=[r['id'] for r in group]
                digest=hashlib.sha256(json.dumps([VERSION,ids,text],ensure_ascii=False).encode()).hexdigest()[:20]
                chunks.append((sid+':chunk:'+kind+':'+digest,sid,kind,group[0]['start'],max(r['end'] for r in group),text,json.dumps(ids),version))
                # One-child overlap for speech only: preserve sentence boundaries.
                i=max(i+1,j-1) if kind=='speech' and j<len(items) else j
        with lib.db() as d:
            d.execute('DELETE FROM rag_chunks WHERE source_id=?',(sid,))
            d.executemany('INSERT INTO rag_chunks VALUES(?,?,?,?,?,?,?,?)',chunks)
        count+=len(chunks)
    return count

def embed_chunks(lib,model=TEXT_MODEL,key='',progress=lambda text:None,source_ids=None):
    tables(lib)
    with lib.db() as d:rows=[dict(r) for r in d.execute('SELECT * FROM rag_chunks ORDER BY id') if r['source_id'] in (set(source_ids) if source_ids is not None else lib.allowed())]
    client=OpenRouter(Config(embedding_model=model),key) if model!=TEXT_MODEL else None
    with lib.db() as d:existing={r[0] for r in d.execute('SELECT chunk_id FROM chunk_vectors WHERE model=?',(model,))}
    pending=[r for r in rows if r['id'] not in existing and (source_ids is None or r['source_id'] in source_ids)]
    for i in range(0,len(pending),64):
        batch=pending[i:i+64];progress(f'Embedding context chunks: {min(i+64,len(pending))}/{len(pending)} ({model})')
        values=client.embed([r['text'] for r in batch]) if client else lib.index._load_text().encode([r['text'] for r in batch],normalize_embeddings=True)
        with lib.db() as d:
            d.executemany('INSERT OR REPLACE INTO chunk_vectors VALUES(?,?,?,?)',[(r['id'],model,len(v),np.asarray(v,dtype='<f4').tobytes()) for r,v in zip(batch,values)])
    if client:client.key=''
    return len(rows)

def cache_queries(lib,queries,model,key=''):
    tables(lib);queries=list(dict.fromkeys(queries));pending=[]
    with lib.db() as d:
        for q in queries:
            h=hashlib.sha256(q.encode()).hexdigest()
            if not d.execute('SELECT 1 FROM retrieval_query_vectors WHERE query_hash=? AND model=?',(h,model)).fetchone():pending.append((h,q))
    for i in range(0,len(pending),32):
        batch=pending[i:i+32]
        if model==TEXT_MODEL:values=lib.index._load_text().encode([q for _,q in batch],normalize_embeddings=True)
        else:values=OpenRouter(Config(embedding_model=model),key).embed([q for _,q in batch])
        with lib.db() as d:d.executemany('INSERT OR IGNORE INTO retrieval_query_vectors VALUES(?,?,?,?)',[(h,model,len(v),np.asarray(v,dtype='<f4').tobytes()) for (h,q),v in zip(batch,values)])

def vector(lib,query,model,key=''):
    h=hashlib.sha256(query.encode()).hexdigest()
    tables(lib)
    with lib.db() as d:r=d.execute('SELECT vector FROM retrieval_query_vectors WHERE query_hash=? AND model=?',(h,model)).fetchone()
    if not r:cache_queries(lib,[query],model,key);return vector(lib,query,model,key)
    a=np.frombuffer(r['vector'],dtype='<f4');return a/max(np.linalg.norm(a),1e-12)

def rank(lib,query,allowed,kinds,mode='hybrid',model=TEXT_MODEL,key='',chunked=True):
    """Score context and children; return original passage IDs, not parent hits.

    Recall@5 is therefore still measured on five original IDs, never on an
    expanded union of all children from five large chunks.
    """
    from rank_bm25 import BM25Okapi
    tables(lib)
    with lib.db() as d:
        docs=[dict(r) for r in d.execute('SELECT * FROM evidence ORDER BY id') if r['source_id'] in allowed and r['kind'] in kinds]
        chunks=[dict(r) for r in d.execute('SELECT * FROM rag_chunks ORDER BY id') if r['source_id'] in allowed and r['kind'] in kinds]
        tv={r['evidence_id']:np.frombuffer(r['vector'],dtype='<f4') for r in d.execute('SELECT evidence_id,vector FROM text_vectors WHERE model=?',(model,))}
        cv={r['chunk_id']:np.frombuffer(r['vector'],dtype='<f4') for r in d.execute('SELECT chunk_id,vector FROM chunk_vectors WHERE model=?',(model,))}
    versions={sid:lib.version(sid) for sid in allowed}
    chunks=[c for c in chunks if c['source_version']==versions[c['source_id']]]
    if not docs:return []
    qs=content_tokens(query)
    def lexical(rows):
        if not rows:return np.zeros(0)
        tokens=[content_tokens(r['text']) or ['__empty__'] for r in rows]
        bm=BM25Okapi(tokens)
        # Positive Robertson IDF (also well-defined for one-document libraries).
        # Count document frequency once per unique term in each document.
        # Recomputing it for every token repeats a corpus scan per occurrence;
        # this equivalent count matters when searching many media files.
        frequencies=Counter(t for row in tokens for t in set(row))
        bm.idf={t:float(np.log(1+(len(tokens)-n+.5)/(n+.5))) for t,n in frequencies.items()}
        return bm.get_scores(qs)
    dbm=lexical(docs);cbm=lexical(chunks);q=vector(lib,query,model,key) if mode!='bm25' else None
    def cos(v):return float(v@q/max(np.linalg.norm(v),1e-12)) if q is not None else 0.
    ds={r['id']:cos(tv[r['id']]) for r in docs if r['id'] in tv};cs={r['id']:cos(cv[r['id']]) for r in chunks if r['id'] in cv}
    parents={}
    for i,c in enumerate(chunks):
        for pid in json.loads(c['members']):parents.setdefault(pid,[]).append((c,cbm[i]))
    lex={};sem={}
    # Weighted direct/context scores avoid treating a chunk as evidence for all
    # its children equally. Exact child wording still decides the citation.
    for i,d in enumerate(docs):
        p=parents.get(d['id'],[]) if chunked else []
        sem[d['id']]=.65*ds.get(d['id'],0)+.35*max((cs.get(c['id'],0) for c,_ in p),default=ds.get(d['id'],0))
        lex[d['id']]=max(float(dbm[i]),0)+.35*max((max(float(b),0) for _,b in p),default=0)
    ranks=[]
    if mode!='semantic':ranks.append((.25 if mode=='hybrid' else 1.,sorted((p for p in lex if lex[p]>0),key=lex.get,reverse=True)))
    if mode!='bm25':ranks.append((1.,sorted(sem,key=sem.get,reverse=True)))
    fused={}
    for w,ids in ranks:
        for i,pid in enumerate(ids):fused[pid]=fused.get(pid,0)+w/(60+i+1)
    screen=bool(re.search(r'\b(on.?screen|written|displayed|subtitle|caption|overlay)\b',query,re.I))
    byid={d['id']:d for d in docs}
    for pid in fused:
        if screen and byid[pid]['kind']=='speech':fused[pid]*=.35
    return [{'id':pid,'score':fused[pid],'semantic_similarity':ds.get(pid,0),'context':max((c for c,_ in parents.get(pid,[])),key=lambda c:cs.get(c['id'],0))['text'] if parents.get(pid) else byid[pid]['text']} for pid in sorted(fused,key=fused.get,reverse=True)[:40]]
