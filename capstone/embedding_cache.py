"""Content-bound child embedding cache; changed text is always re-embedded."""
import hashlib,json
import numpy as np


def input_text(row):return row['text']+'\n'+str(json.loads(row['details']).get('english_translation',''))

def initialise(db):
    db.execute('CREATE TABLE IF NOT EXISTS embedding_input_hashes(evidence_id TEXT,model TEXT,input_hash TEXT,PRIMARY KEY(evidence_id,model))')

def pending(db,rows,model):
    initialise(db)
    valid={r[0]:r[1] for r in db.execute('SELECT h.evidence_id,h.input_hash FROM embedding_input_hashes h JOIN text_vectors v ON v.evidence_id=h.evidence_id AND v.model=h.model WHERE h.model=?',(model,))}
    return [(r,input_text(r),hashlib.sha256(input_text(r).encode()).hexdigest()) for r in rows
        if valid.get(r['id'])!=hashlib.sha256(input_text(r).encode()).hexdigest()]

def save(db,batch,model,vectors):
    if len(batch)!=len(vectors):raise ValueError('Embedding count does not match input count.')
    for (r,text,digest),v in zip(batch,vectors):
        a=np.asarray(v,dtype='<f4')
        if a.ndim!=1 or not len(a) or not np.isfinite(a).all() or not np.any(a):raise ValueError('Invalid embedding vector.')
        db.execute('INSERT OR REPLACE INTO text_vectors VALUES(?,?,?,?)',(r['id'],model,len(a),a.tobytes()))
        db.execute('INSERT OR REPLACE INTO embedding_input_hashes VALUES(?,?,?)',(r['id'],model,digest))

def cloud_children(lib,rows,client,phase):
    model=client.config.embedding_model
    with lib.db() as db:work=pending(db,rows,model)
    completed=len(rows)-len(work)
    phase('Saving multilingual text embeddings',step=5,completed=completed,total=len(rows))
    for i in range(0,len(work),64):
        batch=work[i:i+64];vectors=client.embed([text for _,text,_ in batch])
        with lib.db() as db:save(db,batch,model,vectors)
        completed+=len(batch);phase('Saving multilingual text embeddings',step=5,completed=completed,total=len(rows))
    return len(work)
