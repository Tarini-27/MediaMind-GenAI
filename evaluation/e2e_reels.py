"""End-to-end smoke run on real reels: ask C0/C1/C2 against a library Role 2 has already imported.

No answer key: this checks that the whole pipeline works and records cited answers for human review.
It is not an accuracy measurement. The library is only read; notes, lessons and checkpoints go to the run folder.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mediamind.agents import local_state, storage
from mediamind.agents.graph import context,run_events,close_graph
from mediamind.library.library_service import Library
from mediamind.agents.models import PROMPT_VERSION
from mediamind.security.policy import scrub
from evaluation.run import CONDITIONS,write_line

ROOT=Path(__file__).resolve().parents[1]
SMOKE_QUESTIONS=[
    ('recipe','What recipes have I saved and what ingredients do they use?'),
    ('recipe','Show my saved recipe content'),
    ('workout','What exercises are shown in my saved workout videos?'),
    ('workout','Show my saved workout content'),
    ('place','Which places or travel spots have I saved?'),
    ('place','Show my saved place content'),
    ('learning','What do my saved learning videos teach?'),
    ('learning','Show my saved learning content'),
    ('other','What are my other saved videos about?'),
    ('none','What did my saved car review say about fuel economy?'),
]


def ask(args,run,agent_key):
    results=[]
    with (run/'results.jsonl').open('w',encoding='utf-8') as out:
        for workflow in args.workflows:
            for topic,question in args.questions:
                ctx=context(agent_key,args.agent_model)
                run_id=uuid.uuid4().hex;started=time.monotonic();error=None;last=None
                try:last=list(run_events(run_id,question,ctx,mode=workflow,filters={}))[-1]
                except Exception as ex:error={'type':type(ex).__name__,'message':scrub(str(ex))[:250],'stage':ctx.budget.node or 'graph'}
                answer=(last or {}).get('answer')
                status='error' if error else 'blocked' if (last or {}).get('blocked') else 'abstained' if last and not answer['claims'] else 'ok'
                trace=f"{CONDITIONS[workflow]}-{len(results):02d}.json"
                (run/'traces').mkdir(exist_ok=True)
                (run/'traces'/trace).write_text(json.dumps({'run_id':run_id,'question':question,'events':scrub(ctx.budget.trace)},indent=2,ensure_ascii=False),encoding='utf-8')
                # Citations name the saved source by title so a reviewer can find the reel without looking up IDs.
                cite=lambda p:p.get('title','')+':'+p['id'].partition(':')[2]
                record={'condition':CONDITIONS[workflow],'topic':topic,'question':question,'status':status,'error':error,
                        'answer':{'claims':[{'text':c['text'],'type':c.get('type','fact'),'section':c.get('section',''),
                                             'cited':[cite(p) for p in c['citations']],'verification':c['verification']}
                                            for c in answer['claims']],'unknowns':answer['unknowns']} if answer else None,
                        'retrieved':list((last or {}).get('passage_ids',[])),
                        'usage':{'model_calls':ctx.budget.model_calls,'tool_calls':ctx.budget.calls,'tokens':ctx.budget.tokens,'cost_usd':ctx.models.cost},
                        'latency_s':round(time.monotonic()-started,2),'trace_file':'traces/'+trace}
                results.append(record);write_line(out,record)
                print(f"{record['condition']}  {status:>9}  {question}")
    return results


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library',type=Path,help='Role 2 library folder. Default: CITATION_INDEX_DIR or data/citation-index.')
    p.add_argument('--run-dir',type=Path,help='Default: data/e2e/reels-<time>. Each round of questions gets its own folder under asks/.')
    p.add_argument('--agent-model',default=os.environ.get('AGENT_MODEL',''))
    p.add_argument('--workflows',nargs='+',choices=list(CONDITIONS),default=list(CONDITIONS))
    p.add_argument('--questions',type=Path,help='Optional JSONL of {"topic","question"}; default is the built-in smoke set.')
    return p


def main(argv=None):
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env',override=False)
    args=parser().parse_args(argv)
    args.questions=[(q.get('topic',''),q['question']) for q in map(json.loads,args.questions.read_text().splitlines()) if q] if args.questions else SMOKE_QUESTIONS
    agent_key=os.environ.get('OPENROUTER_API_KEY','')
    if set(args.workflows)-{'fixed'} and not (agent_key and args.agent_model):raise SystemExit('C1/C2 need OPENROUTER_API_KEY and --agent-model (or AGENT_MODEL).')
    saved_library=os.environ.get('CITATION_INDEX_DIR')
    if args.library:os.environ['CITATION_INDEX_DIR']=str(args.library)
    library=Library().directory;sources=len(Library().allowed())
    if not sources:raise SystemExit(f'No ready sources in the Role 2 library at {library}.')
    run=args.run_dir or ROOT/'data'/'e2e'/('reels-'+time.strftime('%Y%m%d-%H%M%S'))
    asked=run/'asks'/('-'.join([time.strftime('%Y%m%d-%H%M%S'),*(CONDITIONS[w] for w in args.workflows),uuid.uuid4().hex[:4]]))
    asked.mkdir(parents=True,exist_ok=False)
    original=(local_state.DATA,local_state.DB)
    local_state.DATA=run/'local-state';local_state.DB=local_state.DATA/'memory.sqlite3'
    try:
        storage.init()
        results=ask(args,asked,agent_key)
    finally:
        try:close_graph()
        finally:
            local_state.DATA,local_state.DB=original
            if saved_library is None:os.environ.pop('CITATION_INDEX_DIR',None)
            else:os.environ['CITATION_INDEX_DIR']=saved_library
    def mean(values):return round(sum(values)/len(values),4) if values else None
    metrics={CONDITIONS[w]:{'mean_tokens':mean([r['usage']['tokens'] for r in rows]),'mean_cost_usd':mean([r['usage']['cost_usd'] or 0 for r in rows]),
                            'mean_latency_s':mean([r['latency_s'] for r in rows]),'mean_model_calls':mean([r['usage']['model_calls'] for r in rows]),
                            'mean_claims':mean([len(r['answer']['claims']) if r['answer'] else 0 for r in rows])}
             for w in args.workflows for rows in [[r for r in results if r['condition']==CONDITIONS[w]]]}
    summary={'run_dir':str(run),'asks_dir':str(asked),'prompt_version':PROMPT_VERSION,'library':str(library),'sources':sources,
             'agent_model':args.agent_model,'answer_key':None,
             'limit':'Smoke run on real reels: no labelled answers, so statuses show pipeline behaviour, not accuracy.',
             'answers':{CONDITIONS[w]:{s:sum(r['status']==s for r in results if r['condition']==CONDITIONS[w]) for s in ('ok','abstained','blocked','error')} for w in args.workflows},
             'agent_cost_usd':round(sum(r['usage']['cost_usd'] or 0 for r in results),5),'metrics':metrics}
    (asked/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))
    print('Results written to',asked)

if __name__=='__main__':main()
