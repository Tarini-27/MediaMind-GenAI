"""Persistent wall-clock stage timings, scoped to each media's latest attempt."""
import json,time
from contextlib import contextmanager

LABELS={1:'Media reading and frame selection',2:'Speech transcription',3:'Visual embeddings',4:'Visual descriptions and OCR',5:'Text and context embeddings',6:'Final index validation'}

def tables(lib):
    with lib.db() as d:d.executescript('''
    CREATE TABLE IF NOT EXISTS workspace_processing_time(source_id TEXT PRIMARY KEY,uploaded_at REAL,queued_at REAL,started_at REAL,finished_at REAL,status TEXT);
    CREATE TABLE IF NOT EXISTS workspace_stage_time(source_id TEXT,step INTEGER,label TEXT,started_at REAL,finished_at REAL,seconds REAL,status TEXT,PRIMARY KEY(source_id,step));
    ''')

def begin(lib,sid):
    tables(lib);now=time.time()
    with lib.db() as d:
        d.execute('INSERT INTO workspace_processing_time(source_id,queued_at,started_at,status) VALUES(?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET started_at=excluded.started_at,finished_at=NULL,status=excluded.status',(sid,now,now,'processing'))
        d.execute('DELETE FROM workspace_stage_time WHERE source_id=?',(sid,))

def finish(lib,sid,status):
    with lib.db() as d:d.execute('UPDATE workspace_processing_time SET finished_at=?,status=? WHERE source_id=?',(time.time(),status,sid))

@contextmanager
def stage(lib,sid,step):
    start=time.time();tick=time.perf_counter();status='complete'
    with lib.db() as d:d.execute('INSERT OR REPLACE INTO workspace_stage_time VALUES(?,?,?,?,?,?,?)',(sid,step,LABELS[step],start,None,None,'processing'))
    try:yield
    except BaseException:status='failed';raise
    finally:
        with lib.db() as d:d.execute('UPDATE workspace_stage_time SET finished_at=?,seconds=?,status=? WHERE source_id=? AND step=?',(time.time(),time.perf_counter()-tick,status,sid,step))

def summary(lib,sid):
    now=time.time()
    with lib.db() as d:
        exists=d.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='workspace_processing_time'").fetchone()
        if not exists:return {'recorded':False,'steps':[{'step':i,'label':s,'seconds':None,'status':'not_recorded'} for i,s in LABELS.items()]}
        row=d.execute('SELECT * FROM workspace_processing_time WHERE source_id=?',(sid,)).fetchone()
        steps={r['step']:dict(r) for r in d.execute('SELECT * FROM workspace_stage_time WHERE source_id=?',(sid,))}
        legacy={r['stage']:json.loads(r['details']) for r in d.execute("SELECT stage,details FROM stages WHERE source_id=? AND stage IN ('speech','frame_embeddings')",(sid,))}
    result={'recorded':bool(row),'steps':[],'processing_seconds':None,'queue_seconds':None,'after_upload_seconds':None}
    if row:
        end=row['finished_at'] or now
        if row['started_at'] is not None:result['processing_seconds']=max(0,end-row['started_at'])
        if row['queued_at'] is not None and row['started_at'] is not None:result['queue_seconds']=max(0,row['started_at']-row['queued_at'])
        if row['uploaded_at'] is not None:result['after_upload_seconds']=max(0,end-row['uploaded_at'])
        result['status']=row['status']
    for i,label in LABELS.items():
        s=steps.get(i)
        if s:
            seconds=s['seconds'] if s['seconds'] is not None else max(0,now-s['started_at'])
            result['steps'].append({'step':i,'label':label,'seconds':seconds,'status':s['status']})
        else:
            historic=legacy.get({2:'speech',3:'frame_embeddings'}.get(i,''),{}).get('seconds') if not row else None
            result['steps'].append({'step':i,'label':label,'seconds':historic,'status':'legacy_recorded' if historic is not None else 'not_recorded'})
    return result
