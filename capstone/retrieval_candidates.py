"""Contextual vectors and diversified BM25/vector RRF candidate retrieval."""
import json,re,threading
from collections import Counter
import numpy as np
from rank_bm25 import BM25Okapi
from .citation_search import content_tokens
from .context_chunks import vector,cache_queries,CLOUD
from .retrieval_context import tables

def rank(lib,query,allowed,kinds,mode='hybrid',model=CLOUD,key=''):
    tables(lib)
    versions={sid:lib.version(sid) for sid in allowed}
    signature=(tuple(sorted(versions.items())),tuple(sorted(kinds)),model)
    if not hasattr(lib,'_candidate_lock'):lib._candidate_lock=threading.RLock()
    with lib._candidate_lock:
        cached=getattr(lib,'_candidate_corpus',None)
        if not cached or cached[0]!=signature:
            with lib.db() as d:
                docs=[dict(r) for r in d.execute('SELECT * FROM evidence ORDER BY start,id') if r['source_id'] in allowed and r['kind'] in kinds]
                views={r['evidence_id']:dict(r) for r in d.execute('SELECT * FROM retrieval_contexts') if r['source_id'] in allowed and r['source_version']==versions[r['source_id']]}
                raw={r['evidence_id']:np.frombuffer(r['vector'],dtype='<f4') for r in d.execute('SELECT * FROM text_vectors WHERE model=?',(model,))}
                contextual={r['input_hash']:np.frombuffer(r['vector'],dtype='<f4') for r in d.execute('SELECT * FROM retrieval_context_vectors WHERE model=?',(model,))}
            if not docs:return []
            plain=[content_tokens(r['text']+' '+json.loads(r['details']).get('english_translation','')) or ['__empty__'] for r in docs]
            expanded=[content_tokens(views[r['id']]['text'] if r['id'] in views else r['text']) or ['__empty__'] for r in docs]
            def bm25(tokens):
                bm=BM25Okapi(tokens);freq=Counter(t for row in tokens for t in set(row));n=len(tokens)
                bm.idf={t:float(np.log(1+(n-v+.5)/(v+.5))) for t,v in freq.items()};return bm
            lexical=bm25(plain);contextlex=bm25(expanded)
            dimensions=len(next(iter(raw.values()))) if raw else 1536
            rawmat=np.stack([raw.get(r['id'],np.zeros(dimensions,dtype=np.float32)) for r in docs])
            rawmat/=np.maximum(np.linalg.norm(rawmat,axis=1,keepdims=True),1e-12)
            ctxmat=np.stack([contextual.get(views.get(r['id'],{}).get('input_hash'),rawmat[i]) for i,r in enumerate(docs)])
            ctxmat/=np.maximum(np.linalg.norm(ctxmat,axis=1,keepdims=True),1e-12)
            cached=(signature,docs,views,lexical,contextlex,rawmat,ctxmat);lib._candidate_corpus=cached
    _,docs,views,lexical,contextlex,rawmat,ctxmat=cached
    queries=[query]
    if lib.config.get('query_decomposition') and key:
        from .query_plan import variants
        queries=variants(lib,query,key)
    if mode!='bm25':cache_queries(lib,queries,model,key)
    fused={};similarity={}
    def vote(indices,weight):
        # Same wording in adjacent frames gets one vote, with original IDs
        # retained for citation. Other sources stay distinct.
        seen=set();position=0
        for i in indices:
            r=docs[i];signature=(r['source_id'],r['kind'],' '.join(r['text'].casefold().split()))
            if signature in seen:continue
            seen.add(signature);fused[i]=fused.get(i,0)+weight/(60+position+1);position+=1
            if position>=100:break
    for qi,qtext in enumerate(queries):
        weight=1. if qi==0 else .65
        if mode!='semantic':
            direct=lexical.get_scores(content_tokens(qtext));context=contextlex.get_scores(content_tokens(qtext))
            score=direct+.18*context
            vote(sorted((i for i in range(len(docs)) if score[i]>0),key=lambda i:score[i],reverse=True),weight*.6)
        if mode!='bm25':
            q=vector(lib,qtext,model,key)
            direct=rawmat@q;sem=.6*direct+.4*(ctxmat@q)
            for i,r in enumerate(docs):similarity[r['id']]=max(similarity.get(r['id'],-1),float(direct[i]))
            vote(sorted(range(len(docs)),key=lambda i:sem[i],reverse=True),weight)
            for kind in sorted(kinds):
                indices=[i for i,r in enumerate(docs) if r['kind']==kind]
                vote(sorted(indices,key=lambda i:sem[i],reverse=True)[:40],weight*.45)
    output=[];seen=set();per_source=Counter();leaders=[]
    for i in sorted(fused,key=fused.get,reverse=True):
        r=docs[i];signature=(r['source_id'],r['kind'],' '.join(r['text'].casefold().split()))
        if signature in seen or per_source[r['source_id']]>=20:continue
        seen.add(signature);per_source[r['source_id']]+=1
        if r['source_id'] not in leaders:leaders.append(r['source_id'])
        view=views.get(r['id'],{}).get('text',r['text'])
        # Put the evidence's local section ahead of broad source context.
        local=view.split('\nLocal section: ',1)[-1].split('\nEvidence: ',1)[0]
        profile=view.split('\nLocal section: ',1)[0]
        output.append({'id':r['id'],'score':fused[i],'semantic_similarity':similarity.get(r['id'],0),
                       'context':local[:550]+'\n'+profile[:300],'source_context':profile[:1200]})
        if len(output)>=64:break
    if lib.config.get('hierarchical_evidence'):
        # Retrieve the local document, not just its most similar fragment.
        # This preserves bare names/quantities and temporal ordering. Repeated
        # frame text remains collapsed and all public IDs stay original.
        known={p['id'] for p in output}
        for sid in leaders[:3]:
            group=[(i,r) for i,r in enumerate(docs) if r['source_id']==sid]
            group=sorted(group,key=lambda x:(x[1]['start'],[int(z) if z.isdigit() else z for z in re.split(r'(\d+)',x[1]['id'])]))
            has_language=any(r['kind'] in ('speech','ocr') for _,r in group)
            for kind in sorted(kinds):
                unique=[];texts=set()
                for i,r in group:
                    if r['kind']!=kind or r['text'] in texts:continue
                    texts.add(r['text']);unique.append((i,r))
                limit=48 if kind in ('speech','ocr') or not has_language else 10
                if len(unique)>limit:unique=unique[:limit//2]+unique[-limit//2:]
                for i,r in unique:
                    view=views.get(r['id'],{}).get('text',r['text']);profile=view.split('\nLocal section: ',1)[0]
                    if r['id'] in known:
                        next(p for p in output if p['id']==r['id'])['expanded']=True;continue
                    known.add(r['id']);output.append({'id':r['id'],'score':fused.get(i,0),'semantic_similarity':similarity.get(r['id'],0),
                        'context':view.split('\nLocal section: ',1)[-1].split('\nEvidence: ',1)[0][:500],
                        'source_context':profile[:1200],'expanded':True})
    return output
