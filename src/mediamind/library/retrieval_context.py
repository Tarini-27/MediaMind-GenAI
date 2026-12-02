"""Derived context views; original quotes, passage IDs and versions stay intact."""
import hashlib,json,re,threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from mediamind.library.context_chunks import CLOUD
from mediamind.provider import OpenRouter,Config

VERSION='source-neighbours-v1'
_embedding_slots=threading.BoundedSemaphore(3)

def tables(lib):
    with lib.db() as d:d.executescript('''
    CREATE TABLE IF NOT EXISTS retrieval_contexts(evidence_id TEXT PRIMARY KEY,source_id TEXT,source_version TEXT,text TEXT,input_hash TEXT);
    CREATE TABLE IF NOT EXISTS retrieval_context_vectors(input_hash TEXT,model TEXT,dimensions INTEGER,vector BLOB,PRIMARY KEY(input_hash,model));
    ''')

def natural(row):
    return (row['start'],[int(x) if x.isdigit() else x for x in re.split(r'(\d+)',row['id'])])

def original(row):
    translation=json.loads(row['details']).get('english_translation','')
    return row['text']+ ('\nEnglish translation (model-generated): '+translation if translation else '')

def build(lib,source_ids=None):
    tables(lib);ids=set(source_ids) if source_ids is not None else set(lib.allowed());total=0
    for sid in sorted(ids):
        version=lib.version(sid)
        with lib.db() as d:rows=sorted([dict(r) for r in d.execute('SELECT * FROM evidence WHERE source_id=?',(sid,))],key=natural)
        unique=[];seen=set()
        for r in rows:
            text=(r['kind'],original(r))
            if text not in seen:unique.append(r);seen.add(text)
        # Source vocabulary supplies entities/headings, never facts to the quote.
        ocr=[original(r) for r in unique if r['kind']=='ocr']
        speech=[original(r) for r in unique if r['kind']=='speech']
        visual=[original(r) for r in unique if r['kind']=='visual']
        profile=' | '.join(ocr[:10]+ocr[-4:]+speech[:2]+speech[-1:]+visual[:1])[:1800]
        prepared=[]
        for kind in ('ocr','speech','visual','provided_text'):
            items=[r for r in unique if r['kind']==kind]
            lookup={original(r):i for i,r in enumerate(items)}
            for r in (r for r in rows if r['kind']==kind):
                i=lookup[original(r)]
                nearby=' '.join(original(x) for x in items[max(0,i-2):i+3])[:1400]
                # Profile is labelled as context: exact citations remain r.text.
                text='Source context: '+profile+'\nLocal section: '+nearby+'\nEvidence: '+original(r)
                digest=hashlib.sha256((VERSION+'\n'+text).encode()).hexdigest()
                prepared.append((r['id'],sid,version,text,digest))
        with lib.db() as d:d.executemany('INSERT OR REPLACE INTO retrieval_contexts VALUES(?,?,?,?,?)',prepared)
        total+=len(prepared)
    lib._candidate_corpus=None
    return total

def embed(lib,key,source_ids=None):
    tables(lib);allowed=set(source_ids) if source_ids is not None else set(lib.allowed())
    with lib.db() as d:
        existing={r[0] for r in d.execute('SELECT input_hash FROM retrieval_context_vectors WHERE model=?',(CLOUD,))}
        texts={r['input_hash']:r['text'] for r in d.execute('SELECT * FROM retrieval_contexts') if r['source_id'] in allowed and r['input_hash'] not in existing}
    work=list(texts.items());batches=[work[i:i+64] for i in range(0,len(work),64)]
    def one(batch):
        client=OpenRouter(Config(embedding_model=CLOUD),key)
        with _embedding_slots:vectors=client.embed([t for _,t in batch])
        client.key=''
        with lib.db() as d:
            for (digest,_),v in zip(batch,vectors):
                a=np.asarray(v,dtype='<f4')
                d.execute('INSERT OR REPLACE INTO retrieval_context_vectors VALUES(?,?,?,?)',(digest,CLOUD,len(a),a.tobytes()))
        return len(batch)
    with ThreadPoolExecutor(max_workers=3) as pool:count=sum(pool.map(one,batches))
    lib._candidate_corpus=None
    return count

def require_ready(lib,sid):
    from mediamind.library.library_service import LibraryError
    tables(lib);version=lib.version(sid)
    with lib.db() as d:
        expected=d.execute('SELECT count(*) FROM evidence WHERE source_id=?',(sid,)).fetchone()[0]
        actual=d.execute('SELECT count(*) FROM retrieval_contexts c JOIN retrieval_context_vectors v ON c.input_hash=v.input_hash AND v.model=? WHERE c.source_id=? AND c.source_version=?',(CLOUD,sid,version)).fetchone()[0]
    if not expected or actual!=expected:raise LibraryError('INDEX_ERROR','Source and section context embeddings are incomplete; retry preparation.',True)
    return actual
