"""End-to-end smoke run on real reels: ingest through the app pipeline, then ask C0/C1/C2 with semantic RAG.

No answer key: this checks that the whole pipeline works and records cited answers for human review.
It is not an accuracy measurement. Data goes to its own folder; the app's own data is never touched.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from capstone import local_state,storage,vector_store
from capstone.graph import context,run_events,close_graph
from capstone.models import PROMPT_VERSION
from capstone.security import scrub
from evaluation.run import CONDITIONS,write_line

ROOT=Path(__file__).resolve().parents[1]
VIDEO_TYPES={'.mp4':'video/mp4','.webm':'video/webm'}
# Below app.MAX_MEDIA so container overhead cannot push a compressed copy over the limit.
COMPRESS_TARGET=14*1024*1024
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


def videos(source):
    """Originals first, so a copy in duplicates/ is the one flagged as the duplicate."""
    found=[p for p in source.rglob('*') if p.is_file() and p.suffix.lower() in VIDEO_TYPES]
    return sorted(found,key=lambda p:('duplicates' in p.relative_to(source).parts,p.relative_to(source).as_posix()))


def compress(path,target_dir):
    """Re-encode to at most 720p with a bitrate sized from the duration; originals are never modified."""
    import imageio_ffmpeg
    exe=imageio_ffmpeg.get_ffmpeg_exe()
    _,seconds=imageio_ffmpeg.count_frames_and_secs(str(path))
    out=target_dir/(path.stem+'-compressed.mp4');target_dir.mkdir(parents=True,exist_ok=True)
    audio=96_000;budget=COMPRESS_TARGET*8/max(seconds,1)
    for factor in (0.9,0.7,0.5):
        video=max(100_000,int(budget*factor-audio))
        subprocess.run([exe,'-y','-loglevel','error','-i',str(path),'-vf',"scale=-2:'min(720,ih)'",'-c:v','libx264','-preset','veryfast',
                        '-b:v',str(video),'-maxrate',str(video),'-bufsize',str(video*2),'-c:a','aac','-b:a',str(audio),
                        '-movflags','+faststart',str(out)],check=True)
        if out.stat().st_size<=app.MAX_MEDIA:return out,seconds
    raise ValueError(f'Could not compress below {app.MAX_MEDIA//(1024*1024)} MB.')


def note_summary(job):
    note=app.normalise_note(json.loads(job['recipe'])) if job.get('recipe') else {}
    kinds={}
    for e in note.get('evidence',[]):kinds[e['kind']]=kinds.get(e['kind'],0)+1
    return {'title':note.get('title',''),'category':note.get('category',''),'evidence_by_kind':kinds,
            'evidence':[{'id':e['id'],'kind':e['kind'],'timestamp':e.get('timestamp',''),'quote':e['quote'][:300]} for e in note.get('evidence',[])]}


def ingest(args,run,key):
    """Save → Gemini extraction → evidence checks → embedding, using the app's own job pipeline synchronously."""
    report=[]
    with (run/'ingest.jsonl').open('w',encoding='utf-8') as out:
        for path in videos(args.source):
            rel=path.relative_to(args.source).as_posix();size=path.stat().st_size
            line={'file':rel,'folder':rel.split('/')[0],'size_mb':round(size/1048576,1),'compressed':False,'job_id':None,
                  'status':'skipped','duplicate':False,'error':None,'seconds':None,'usage':None}
            started=time.monotonic()
            try:
                media_path=path
                if size>app.MAX_MEDIA:
                    if not args.compress:raise ValueError('Over the app media limit; rerun with --compress.')
                    media_path,_=compress(path,run/'compressed');line['compressed']=True
                    line['compressed_mb']=round(media_path.stat().st_size/1048576,1)
                created=app.create_job(rel,VIDEO_TYPES[path.suffix.lower()],media_path.read_bytes(),'','gemini',args.extract_model,
                                       key=key,topic='auto',auto_index=True)
                line['job_id']=created['id'];line['duplicate']=created['duplicate']
                if not created['duplicate']:
                    app.JOBS.get_nowait();app.process(created['id'])
                job=app.get_job(created['id'])
                line['status']=job['status'];line['error']=job.get('error')
                line['usage']=(json.loads(job.get('metrics') or '{}')).get('usage')
                if job.get('recipe'):line['note']=note_summary(job)
            except Exception as ex:
                line['status']='failed';line['error']=scrub(str(ex))[:300]
            line['seconds']=round(time.monotonic()-started,1)
            report.append(line);write_line(out,line)
            print(f"{line['status']:>9}  {rel}"+(' (duplicate)' if line['duplicate'] else '')+(f"  {line['error']}" if line['error'] else ''))
    return report


def ask(args,run,agent_key,embedding_key):
    files={}
    with app.conn() as c:
        for row in c.execute("SELECT id,filename FROM jobs"):files[row['id']]=row['filename']
    results=[]
    with (run/'results.jsonl').open('w',encoding='utf-8') as out:
        for workflow in args.workflows:
            for topic,question in args.questions:
                ctx=context(agent_key,args.agent_model,'openrouter',semantic=True,embedding_key=embedding_key)
                run_id=uuid.uuid4().hex;started=time.monotonic();error=None;last=None
                try:last=list(run_events(run_id,question,ctx,mode=workflow,filters={}))[-1]
                except Exception as ex:error={'type':type(ex).__name__,'message':scrub(str(ex))[:250],'stage':ctx.budget.node or 'graph'}
                answer=(last or {}).get('answer')
                status='error' if error else 'blocked' if (last or {}).get('blocked') else 'abstained' if last and not answer['claims'] else 'ok'
                trace=f"{CONDITIONS[workflow]}-{len(results):02d}.json"
                (run/'traces').mkdir(exist_ok=True)
                (run/'traces'/trace).write_text(json.dumps({'run_id':run_id,'question':question,'events':scrub(ctx.budget.trace)},indent=2,ensure_ascii=False),encoding='utf-8')
                cite=lambda pid:files.get(pid.split(':')[0],pid.split(':')[0])+':'+pid.split(':')[1]
                record={'condition':CONDITIONS[workflow],'topic':topic,'question':question,'status':status,'error':error,
                        'answer':{'claims':[{'text':c['text'],'type':c.get('type','fact'),'section':c.get('section',''),
                                             'cited':[cite(p['id']) for p in c['citations']],'verification':c['verification']}
                                            for c in answer['claims']],'unknowns':answer['unknowns']} if answer else None,
                        'retrieved':[cite(i) for i in (last or {}).get('passage_ids',[])],
                        'usage':{'model_calls':ctx.budget.model_calls,'tool_calls':ctx.budget.calls,'tokens':ctx.budget.tokens,'cost_usd':ctx.models.cost},
                        'latency_s':round(time.monotonic()-started,2),'trace_file':'traces/'+trace}
                results.append(record);write_line(out,record)
                print(f"{record['condition']}  {status:>9}  {question}")
    return results


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'reels'/'reels'/'Videos')
    p.add_argument('--run-dir',type=Path,help='Default: data/e2e/reels-<time>. Reuse an existing one with --skip-ingest.')
    p.add_argument('--skip-ingest',action='store_true',help='Ask questions against an already-ingested run directory (no extraction cost).')
    p.add_argument('--compress',action='store_true',help='Make compressed copies of videos over the app media limit (needs imageio-ffmpeg).')
    p.add_argument('--extract-model',default=app.MODEL)
    p.add_argument('--agent-model',default=os.environ.get('AGENT_MODEL',''))
    p.add_argument('--workflows',nargs='+',choices=list(CONDITIONS),default=list(CONDITIONS))
    p.add_argument('--questions',type=Path,help='Optional JSONL of {"topic","question"}; default is the built-in smoke set.')
    return p


def main(argv=None):
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env',override=False)
    args=parser().parse_args(argv)
    args.questions=[(q.get('topic',''),q['question']) for q in map(json.loads,args.questions.read_text().splitlines()) if q] if args.questions else SMOKE_QUESTIONS
    gemini_key=os.environ.get('GEMINI_API_KEY','');agent_key=os.environ.get('OPENROUTER_API_KEY','')
    embed_openrouter=os.environ.get('EMBED_PROVIDER','gemini')=='openrouter'
    embedding_key=agent_key if embed_openrouter else gemini_key
    if not args.skip_ingest and not gemini_key:raise SystemExit('Extraction needs GEMINI_API_KEY in .env.')
    if not embedding_key:raise SystemExit('Semantic search needs an embedding key (GEMINI_API_KEY, or OPENROUTER_API_KEY with EMBED_PROVIDER=openrouter).')
    if set(args.workflows)-{'fixed'} and not (agent_key and args.agent_model):raise SystemExit('C1/C2 need OPENROUTER_API_KEY and --agent-model (or AGENT_MODEL).')
    run=args.run_dir or ROOT/'data'/'e2e'/('reels-'+time.strftime('%Y%m%d-%H%M%S'))
    if args.skip_ingest and not (run/'data'/'knowledge.sqlite3').exists():raise SystemExit(f'No ingested data in {run}.')
    if not args.skip_ingest and run.exists() and any(run.iterdir()):raise SystemExit(f'Run directory already has data: {run}')
    run.mkdir(parents=True,exist_ok=True)
    # Reels are ingested into the legacy store; notes and lessons stay in the same run folder.
    original=(app.DATA,app.DB,local_state.DATA,local_state.DB,os.environ.get('SOURCE_BACKEND'))
    app.DATA=run/'data';app.DB=app.DATA/'knowledge.sqlite3'
    local_state.DATA=app.DATA;local_state.DB=app.DATA/'memory.sqlite3';os.environ['SOURCE_BACKEND']='legacy'
    try:
        app.init();storage.init()
        report=[] if args.skip_ingest else ingest(args,run,gemini_key)
        # Each round of questions keeps its own results and traces, so earlier rounds are never overwritten or mixed in.
        asked=run/'asks'/('-'.join([time.strftime('%Y%m%d-%H%M%S'),*(CONDITIONS[w] for w in args.workflows),uuid.uuid4().hex[:4]]))
        asked.mkdir(parents=True,exist_ok=False)
        results=ask(args,asked,agent_key,embedding_key)
    finally:
        try:close_graph()
        finally:
            vector_store.close();app.DATA,app.DB,local_state.DATA,local_state.DB,backend=original
            if backend is None:os.environ.pop('SOURCE_BACKEND',None)
            else:os.environ['SOURCE_BACKEND']=backend
    def mean(values):return round(sum(values)/len(values),4) if values else None
    metrics={CONDITIONS[w]:{'mean_tokens':mean([r['usage']['tokens'] for r in rows]),'mean_cost_usd':mean([r['usage']['cost_usd'] or 0 for r in rows]),
                            'mean_latency_s':mean([r['latency_s'] for r in rows]),'mean_model_calls':mean([r['usage']['model_calls'] for r in rows]),
                            'mean_claims':mean([len(r['answer']['claims']) if r['answer'] else 0 for r in rows])}
             for w in args.workflows for rows in [[r for r in results if r['condition']==CONDITIONS[w]]]}
    summary={'run_dir':str(run),'asks_dir':str(asked),'prompt_version':PROMPT_VERSION,'source':str(args.source),'extract_model':args.extract_model,'agent_model':args.agent_model,
             'embedding_provider':'openrouter' if embed_openrouter else 'gemini','answer_key':None,
             'limit':'Smoke run on real reels: no labelled answers, so statuses show pipeline behaviour, not accuracy.',
             'ingest':{s:sum(r['status']==s and not r['duplicate'] for r in report) for s in ('approved','failed','skipped')} if report else 'skipped (reused)',
             'compressed':sum(r['compressed'] for r in report),'duplicates_detected':sum(r['duplicate'] for r in report),
             'extraction_tokens':sum(((r.get('usage') or {}).get('totalTokenCount') or 0) for r in report if not r['duplicate']),
             'answers':{CONDITIONS[w]:{s:sum(r['status']==s for r in results if r['condition']==CONDITIONS[w]) for s in ('ok','abstained','blocked','error')} for w in args.workflows},
             'agent_cost_usd':round(sum(r['usage']['cost_usd'] or 0 for r in results),5),'metrics':metrics}
    for folder in (asked,run):(folder/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    shutil.copyfile(asked/'results.jsonl',run/'results.jsonl')
    print(json.dumps(summary,indent=2))
    print('Results written to',asked)

if __name__=='__main__':main()
