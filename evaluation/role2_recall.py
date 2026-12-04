"""Retrieval-only Recall@5 over independently labelled passage IDs; no agent calls."""
import argparse,hashlib,json,statistics,time
from pathlib import Path
from mediamind.library.library_service import Library

def recall_at_5(retrieved,relevant):
    relevant=set(relevant)
    return len(set(retrieved[:5])&relevant)/len(relevant) if relevant else None

def evaluate(path,output,config=None):
    lib=Library()
    if config:lib.config=json.loads(Path(config).read_text())
    cases=[json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if not cases:raise ValueError('Labelled query set is empty.')
    rows=[]
    for case in cases:
        expected=case['relevant_passage_ids']
        if not isinstance(expected,list):raise ValueError('relevant_passage_ids must be a list.')
        if any(lib.passage(pid,False) is None for pid in expected):raise ValueError('Label contains unknown/deleted passage IDs. Obtain labels matching this corpus.')
        start=time.monotonic()
        row={'id':case['id'],'error':'','recall_at_5':0. if expected else None}
        try:
            result=lib.search_passages(case['query'],category=case.get('category','all'),collection_id=case.get('collection_id',''),
                rerank=bool(lib.config.get('rerank',False)),modality=case.get('modality','multimodal'))
            found=[p.id for p in result.passages[:5]]
            row.update(retrieved_ids=found,recall_at_5=recall_at_5(found,expected),warnings=result.warnings,
                no_match_correct=not found if not expected else None)
        except Exception as error:row['error']=type(error).__name__
        row['latency_seconds']=time.monotonic()-start;rows.append(row)
    values=[r['recall_at_5'] for r in rows if r['recall_at_5'] is not None]
    report={'dataset_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'queries':len(rows),
        'labelled_positive_queries':len(values),'recall_at_5':sum(values)/len(values) if values else None,
        'errors':sum(bool(r['error']) for r in rows),'median_latency_seconds':statistics.median(r['latency_seconds'] for r in rows),
        'config':lib.config,'limitation':'Retrieval coverage only; not answer correctness or citation entailment. Labels must be independently reviewed.','runs':rows}
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(report,indent=2));return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--queries',type=Path,required=True);p.add_argument('--output',type=Path,default=Path('data/role2-recall.json'));p.add_argument('--config',type=Path)
    a=p.parse_args();print(json.dumps(evaluate(a.queries,a.output,a.config),indent=2))
