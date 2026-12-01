"""Four typed FastMCP servers. No arbitrary URLs, paths, code or shell tools."""
import argparse
import asyncio
import json
import os
import time
from typing import Any
from pydantic import BaseModel, Field
from fastmcp import FastMCP, Client
import app
from . import retrieval, storage
from .security import INJECTION, TOOLS, scrub

class ToolResult(BaseModel):
    ok:bool=True
    data:dict[str,Any]=Field(default_factory=dict)
    error:str=''
    code:str=''

media=FastMCP('media-tools')
knowledge=FastMCP('knowledge-search')
validation=FastMCP('validation-engine')
actions=FastMCP('notes-actions')
READ={'readOnlyHint':True,'destructiveHint':False,'openWorldHint':False}
WRITE={'readOnlyHint':False,'destructiveHint':False,'idempotentHint':True,'openWorldHint':False}

@media.tool(annotations=READ)
def inspect_source(source_id:str)->ToolResult:
    """Read original media metadata and approved extraction, without performing analysis."""
    row=app.get_job(source_id)
    if not row or row['status']!='approved':return ToolResult(ok=False,error='Approved source not found.',code='NOT_FOUND')
    return ToolResult(data={'source':app.public_job(row)})

@knowledge.tool(annotations=READ)
def search_passages(query:str,category:str='all',collection_id:str='',after:float=0,before:float=0,
                    defenses:bool=True,modality:str='multimodal',rerank:bool=True)->ToolResult:
    """Retrieve approved source evidence with passage IDs and saved dates."""
    try:return ToolResult(data=retrieval.retrieve(query,category,collection_id,after,before,defenses=defenses,modality=modality,rerank=rerank))
    except ValueError:return ToolResult(ok=False,error='Retrieval failed.',code='RETRIEVAL_ERROR')

LIST_LIMIT=30
READ_LIMIT=5
PER_SOURCE=8
# Shared across one read: a single source can show nearly all its quotes, five sources keep PER_SOURCE each.
EVIDENCE_BUDGET=100

def source_evidence(filters):
    by_source={}
    for p in retrieval.passages(**filters):
        by_source.setdefault(p['source_id'],[]).append({k:v for k,v in p.items() if not k.startswith('_')})
    return by_source

def summary_item(sid,passage,note,defenses):
    """A summary is the extraction model's description, not a quote; an unsafe or empty one yields None."""
    summary=note.get('summary','').strip()
    if not summary or defenses and INJECTION.search(summary):return None
    return {**passage,'id':sid+':summary','text':scrub(summary),'kind':'note_summary','timestamp':'','seconds':None,'timestamp_quality':'not_available'}

def note_of(sid):return app.normalise_note(json.loads(app.get_job(sid)['recipe']))

@knowledge.tool(annotations=READ)
def list_sources(category:str='all',collection_id:str='',after:float=0,before:float=0,
                 defenses:bool=True,modality:str='multimodal')->ToolResult:
    """List approved saved sources, newest first, each as one citable whole-source summary with its title and category."""
    by_source=source_evidence({'category':category,'collection_id':collection_id,'after':after,'before':before,'defenses':defenses,'modality':modality})
    items=[summary_item(sid,evidence[0],note_of(sid),defenses) or evidence[0] for sid,evidence in by_source.items()]
    return ToolResult(data={'passages':items[:LIST_LIMIT],'total_sources':len(items),'truncated':len(items)>LIST_LIMIT})

@knowledge.tool(annotations=READ)
def read_sources(source_ids:list[str],category:str='all',collection_id:str='',after:float=0,before:float=0,
                 defenses:bool=True,modality:str='multimodal')->ToolResult:
    """Read up to five approved saved sources in full: summary, ingredients, steps and key points, each linked to citable evidence."""
    wanted=list(dict.fromkeys(str(s)[:64] for s in source_ids))[:READ_LIMIT]
    by_source=source_evidence({'category':category,'collection_id':collection_id,'after':after,'before':before,'defenses':defenses,'modality':modality})
    sources=[];passages=[];missing=[]
    per=max(PER_SOURCE,EVIDENCE_BUDGET//max(1,len(wanted)))
    for sid in wanted:
        evidence=by_source.get(sid)
        if not evidence:missing.append(sid);continue
        note=note_of(sid);known={p['id'] for p in evidence}
        safe=lambda text:scrub(text) if not (defenses and INJECTION.search(text)) else ''
        def items(field,text):
            out=[]
            for item in note.get(field,[]):
                value=safe(text(item))
                if value:out.append({'text':value,'evidence':[sid+':'+e for e in item.get('evidence_ids',[]) if sid+':'+e in known]})
            return out
        amount=lambda i:'' if i.get('quantity','').strip().lower() in ('','not stated') else ' '+i['quantity'].strip()
        fields={'ingredients':items('ingredients',lambda i:(i.get('name','')+amount(i)).strip()),
                'steps':items('steps',lambda i:i.get('text','')),'key_points':items('key_points',lambda i:i.get('text',''))}
        # Evidence linked to structured fields is kept first so the cap drops unlinked passages before linked ones.
        linked={pid for f in fields.values() for item in f for pid in item['evidence']}
        kept={p['id'] for p in sorted(evidence,key=lambda p:p['id'] not in linked)[:per]}
        chosen=[p for p in evidence if p['id'] in kept]
        for f in fields.values():
            for item in f:item['evidence']=[pid for pid in item['evidence'] if pid in kept]
        summary=summary_item(sid,evidence[0],note,defenses)
        sources.append({'source_id':sid,'title':evidence[0]['title'],'category':evidence[0]['category'],
                        'summary_id':summary['id'] if summary else '',**fields,'evidence_truncated':len(evidence)>per})
        passages.extend(([summary] if summary else [])+chosen)
    return ToolResult(data={'sources':sources,'passages':passages,'missing':missing})

@knowledge.tool(annotations=READ)
def get_passage(passage_id:str)->ToolResult:
    """Read one evidence passage by stable identifier."""
    result=retrieval.get_passage(passage_id)
    return ToolResult(data={'passage':result}) if result else ToolResult(ok=False,error='Passage not found.',code='NOT_FOUND')

@validation.tool(annotations=READ)
def verify_claims(claims:list[dict[str,Any]],allowed:list[dict[str,Any]])->ToolResult:
    """Check citation membership and exact quote support; semantic entailment requires model review."""
    by_id={p['id']:p for p in allowed};good=[];issues=[]
    for i,claim in enumerate(claims[:20]):
        text=str(claim.get('text',''))[:1500].strip()
        refs=claim.get('passage_ids',[])
        if not isinstance(refs,list) or not refs or any(not isinstance(r,str) or r not in by_id for r in refs):
            issues.append({'claim':i,'reason':'Missing or unknown citation.'});continue
        refs=list(dict.fromkeys(refs))
        # Always preserve source metadata from retrieval, never from the model.
        item={'text':text,'citations':[by_id[r] for r in refs],
              'verification':'exact_source_quote' if any(text==by_id[r]['text'] for r in refs) else 'citation_check_only'}
        # A suggestion is never labelled as a verified fact, even if it repeats a quote.
        if claim.get('type')=='suggestion':item.update(type='suggestion',verification='suggestion_cited_sources')
        section=str(claim.get('section') or '')[:80].strip()
        if section:item['section']=section
        good.append(item)
    return ToolResult(data={'claims':good,'issues':issues})

@actions.tool(annotations=WRITE)
def publish_note(run_id:str,payload:dict[str,Any],approval_hash:str)->ToolResult:
    """Write the exact approved answer to the local mock notebook. Requires graph-issued grant."""
    # The action server has a separate short-lived capability minted by the API
    # only after interrupt approval. A payload digest alone is not authority.
    from .grants import consume
    if not consume(run_id,payload,approval_hash):return ToolResult(ok=False,error='No valid approval grant.',code='APPROVAL_REQUIRED')
    try:return ToolResult(data=storage.publish(run_id,payload,approval_hash))
    except ValueError as ex:return ToolResult(ok=False,error=str(ex),code='STALE_APPROVAL')

SERVERS={'media':media,'knowledge':knowledge,'validation':validation,'actions':actions}
TOOLS_MAP={'search_passages':'knowledge','list_sources':'knowledge','read_sources':'knowledge','get_passage':'knowledge','verify_claims':'validation','publish_note':'actions'}

def result_summary(data):
    """Identifiers and counts only; evidence text stays out of traces."""
    if isinstance(data.get('passages'),list):return {'passage_ids':[p.get('id') for p in data['passages']]}
    if isinstance(data.get('passage'),dict):return {'passage_ids':[data['passage'].get('id')]}
    if isinstance(data.get('claims'),list):return {'claims':len(data['claims']),'issues':len(data.get('issues',[]))}
    return {}

async def call_tool(name,args,budget,agent):
    entry=budget.tool(agent,name,args)
    started=time.monotonic();entry['ok']=False
    try:
        kind=TOOLS_MAP[name]
        # Remote read tools in Compose; write action stays in process so grants are
        # never sent over the network. The standalone write server is deny-by-default.
        target=os.environ.get('MCP_'+kind.upper()+'_URL') if kind!='actions' else None
        async with Client(target or SERVERS[kind]) as client:
            result=await client.call_tool(name,args)
            structured=result.structured_content
            if not structured:
                import json
                structured=json.loads(result.content[0].text)
        if 'result' in structured:structured=structured['result']
        if not structured.get('ok'):
            TOOLS.labels(agent,name,'error').inc()
            entry['error']=structured.get('code') or 'TOOL_ERROR'
            raise ValueError(structured.get('error','Tool failed.'))
        TOOLS.labels(agent,name,'ok').inc()
        entry['ok']=True;entry['result']=result_summary(structured['data'])
        return structured['data']
    finally:entry['latency_ms']=round((time.monotonic()-started)*1000)


def invoke(name,args,budget,agent):return asyncio.run(call_tool(name,args,budget,agent))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('server',choices=SERVERS)
    parser.add_argument('--port',type=int,default=8901)
    opts=parser.parse_args()
    SERVERS[opts.server].run(transport='http',host='0.0.0.0',port=opts.port)
