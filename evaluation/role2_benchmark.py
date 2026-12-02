"""Evaluate the unchanged English questions against the bundled current index."""
import argparse,json,os,statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from mediamind.library.library_service import Library
from mediamind.provider import OpenRouter

ROOT=Path(__file__).resolve().parents[1]

def run(offline=False):
    cases=[json.loads(l) for l in (ROOT/'evaluation/queries.jsonl').read_text().splitlines() if l.strip()]
    cases=[c for c in cases if c.get('scorable',True)]
    if offline:os.environ['OPENROUTER_API_KEY']='offline-cache-verification-no-network'
    lib=Library()
    versions={sid:lib.version(sid) for sid in lib.allowed()}
    for c in cases:
        if any(versions.get(sid)!=v for sid,v in c.get('source_versions',{}).items()):raise ValueError('Source versions changed; labels require review.')
    def one(c):
        result=lib.search_passages(c['query'],modality=c['modality'])
        found={p.id for p in result.passages[:5]};gold=set(c['relevant_passage_ids'])
        return {'id':c['id'],'hit':bool(found&gold) if c['source_id'] else None,
                'recall':len(found&gold)/len(gold) if gold else None,
                'correct_empty':not found if not c['source_id'] else None}
    if offline:
        with patch.object(OpenRouter,'request',side_effect=RuntimeError('Network/model calls disabled during package verification')) as request:
            with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(one,cases))
            assert request.call_count==0
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(one,cases))
    positives=[r for r in rows if r['hit'] is not None];negative=[r for r in rows if r['correct_empty'] is not None]
    summary={'supported':len(positives),'hits':sum(r['hit'] for r in positives),'hit_at_5':statistics.mean(r['hit'] for r in positives),
             'passage_recall_at_5':statistics.mean(r['recall'] for r in positives),'unsupported':len(negative),
             'unsupported_correctly_empty':sum(r['correct_empty'] for r in negative),'offline_verification':offline}
    print(json.dumps(summary,indent=2));return summary

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--offline-check',action='store_true');a=p.parse_args();run(a.offline_check)
