"""Create source summaries/items for existing media without reindexing embeddings."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from dotenv import load_dotenv
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from mediamind.library.library_service import Library
from mediamind.library.source_documents import build


def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--all',action='store_true')
    group.add_argument('--source-id',action='append')
    p.add_argument('--offline',action='store_true',help='Extractive fallback only; no inferred ingredients.')
    p.add_argument('--force',action='store_true')
    p.add_argument('--jobs',type=int,choices=(1,2,3),default=2)
    p.add_argument('--env-file',default='.env')
    a=p.parse_args();load_dotenv(a.env_file)
    key='' if a.offline else os.environ.get('OPENROUTER_API_KEY','')
    if not a.offline and not key:p.error('Set OPENROUTER_API_KEY or provide your ignored .env file; do not put the key in command arguments.')
    lib=Library();sids=list(lib.allowed()) if a.all else list(dict.fromkeys(a.source_id))
    if any(not lib.entry(sid) for sid in sids):p.error('A requested source ID is missing or deleted.')
    def one(sid):
        try:return {'source_id':sid,**build(lib,sid,key,force=a.force)}
        except Exception:return {'source_id':sid,'error':'BACKFILL_FAILED: check local storage and retry.'}
    results=[]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for result in pool.map(one,sids):
            results.append(result);print(json.dumps(result),flush=True)
    counts={}
    for r in results:
        name=r.get('method','error');counts[name]=counts.get(name,0)+1
    print(json.dumps({'sources':len(results),'results':counts}),flush=True)
    if any('error' in r for r in results):return 1
    if key and any(r.get('method')=='extractive_fallback' for r in results):return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
