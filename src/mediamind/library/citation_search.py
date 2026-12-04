"""Read-only search over the prepared evidence database and frame vectors.

Returns candidates and original evidence, not generated answers. Separate vector
spaces are fused by ranks, never compared directly. No shared API key is needed.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import sqlite3
from contextlib import contextmanager

from mediamind.library.dense_media import OUT,ROOT,MEDIA,CLIP_MODEL
from mediamind.provider import unicode_tokens
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

def content_tokens(text):
    # Negation carries meaning; retain it even though ordinary stoplists drop it.
    return [t for t in unicode_tokens(text) if t not in ENGLISH_STOP_WORDS or t in {'no','not','without','never'}]

TEXT_MODEL='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'


class CitationIndex:
    def __init__(self,directory=OUT,media=MEDIA,models=ROOT/'data/models'):
        self.directory=Path(directory);self.media=Path(media);self.models=Path(models)
        self._text_model=None;self._clip=None;self._processor=None
        manifest=self.directory/'model-manifest.json'
        self.model_manifest=json.loads(manifest.read_text()) if manifest.is_file() else {}

    @contextmanager
    def db(self):
        path=self.directory/'evidence.sqlite3'
        if not path.is_file():raise ValueError('Prepared evidence database is missing.')
        db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
        try:yield db
        finally:db.close()

    def source(self,source_id):
        with self.db() as db:row=db.execute('SELECT * FROM sources WHERE id=?',(source_id,)).fetchone()
        if not row:return None
        item=dict(row);item['metadata']=json.loads(item['metadata']);return item

    def evidence(self,evidence_id):
        with self.db() as db:
            row=db.execute('SELECT * FROM evidence WHERE id=?',(evidence_id,)).fetchone()
            if row:
                result=dict(row);result['details']=json.loads(result['details'])
            else:
                frame=db.execute('SELECT * FROM frames WHERE id=?',(evidence_id,)).fetchone()
                if not frame:return None
                result={'id':frame['id'],'source_id':frame['source_id'],'kind':'frame','start':frame['seconds'],
                    'end':frame['seconds'],'text':'','method':CLIP_MODEL,'details':{'frame_index':frame['frame_index'],
                    'pts':frame['pts'],'time_base':frame['time_base'],'timestamp_quality':'decoded_pts',
                    'human_verified':False,'candidate_only':True}}
        source=self.source(result['source_id']);result['filename']=source['filename']
        result['citation']={'source_id':source['id'],'passage_id':result['id'],'video':source['filename'],
            'start_seconds':result['start'],'end_seconds':result['end'],
            'source_uri':'media/'+source['filename'],'timestamp_quality':result['details'].get('timestamp_quality','unknown')}
        result['context']=[]
        if result['kind']=='speech':
            with self.db() as db:
                before=db.execute("SELECT id,start,end,text FROM evidence WHERE source_id=? AND kind='speech' AND end<=? AND id<>? ORDER BY end DESC LIMIT 1",
                    (result['source_id'],result['start'],result['id'])).fetchall()
                after=db.execute("SELECT id,start,end,text FROM evidence WHERE source_id=? AND kind='speech' AND start>=? AND id<>? ORDER BY start LIMIT 1",
                    (result['source_id'],result['end'],result['id'])).fetchall()
            result['context']=[dict(r) for r in before+after]
        return result

    def frame_image(self,frame_id):
        import av
        with self.db() as db:row=db.execute('SELECT * FROM frames WHERE id=?',(frame_id,)).fetchone()
        if not row:raise ValueError('Frame not found.')
        source=self.source(row['source_id']);path=self.media/source['filename']
        if not path.is_file():raise ValueError('Source video missing; place the curated originals in the media directory.')
        with path.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
        if checksum!=source['sha256']:raise ValueError('Source hash changed; citation is stale.')
        if source['metadata'].get('media_type')=='image':
            from PIL import Image
            buffer=io.BytesIO()
            with Image.open(path) as image:image.convert('RGB').save(buffer,format='PNG')
            return {'evidence':self.evidence(frame_id),'mime':'image/png','image_base64':base64.b64encode(buffer.getvalue()).decode()}
        with av.open(str(path)) as container:
            stream=container.streams.video[0]
            container.seek(row['pts'],stream=stream,backward=True)
            for frame in container.decode(video=0):
                if frame.pts==row['pts']:
                    buffer=io.BytesIO();frame.to_image().save(buffer,format='PNG')
                    return {'evidence':self.evidence(frame_id),'mime':'image/png',
                        'image_base64':base64.b64encode(buffer.getvalue()).decode()}
        raise ValueError('Could not reproduce the cited frame exactly.')

    def _load_text(self):
        if self._text_model is None:
            from sentence_transformers import SentenceTransformer
            location=self.models/'multilingual-minilm'
            revision=self.model_manifest.get(TEXT_MODEL,{}).get('revision')
            self._text_model=SentenceTransformer(str(location) if location.is_dir() else TEXT_MODEL,device='cpu',
                **({'revision':revision} if revision and not location.is_dir() else {}))
        return self._text_model

    def _load_clip(self):
        if self._clip is None:
            from transformers import CLIPModel,CLIPProcessor
            location=self.models/'clip-vit-base-patch32';local=location.is_dir();location=str(location) if local else CLIP_MODEL
            revision=self.model_manifest.get(CLIP_MODEL,{}).get('revision')
            kwargs={'revision':revision} if revision and not local else {}
            self._clip=CLIPModel.from_pretrained(location,**kwargs).eval()
            self._processor=CLIPProcessor.from_pretrained(location,**kwargs)
        return self._clip,self._processor

    def search(self,query,limit=8,include_frames=True,source_id='',allowed_source_ids=None,evidence_kinds=None,retrieval_mode='hybrid'):
        import numpy as np,torch
        from mediamind.library.lexical import bm25
        if not isinstance(query,str) or not query.strip() or len(query)>2000 or not 1<=limit<=20:
            raise ValueError('Use a nonempty query up to 2000 characters and limit 1–20.')
        if retrieval_mode not in ('bm25','semantic','hybrid'):raise ValueError('Unsupported retrieval mode.')
        with self.db() as db:
            sources={r['id']:dict(r) for r in db.execute('SELECT * FROM sources')}
            docs=[dict(r) for r in db.execute('SELECT * FROM evidence ORDER BY id')
                if (not source_id or r['source_id']==source_id)
                and (allowed_source_ids is None or r['source_id'] in allowed_source_ids)
                and (evidence_kinds is None or r['kind'] in evidence_kinds)]
            text_rows=db.execute('SELECT evidence_id,dimensions,vector FROM text_vectors WHERE model=?',(TEXT_MODEL,)).fetchall() if retrieval_mode!='bm25' else []
            frame_rows=db.execute('''SELECT v.frame_id,v.vector,v.dimensions,f.source_id,f.seconds
                FROM frame_vectors v JOIN frames f ON f.id=v.frame_id WHERE v.model=? ORDER BY f.source_id,f.frame_index''',(CLIP_MODEL,)).fetchall() if include_frames and retrieval_mode!='bm25' else []
        ranks=[];scores={};all_ids={d['id'] for d in docs};doc_by_id={d['id']:d for d in docs}
        if docs:
            tokens=[content_tokens(d['text']) or ['__empty__'] for d in docs]
            qt=content_tokens(query);bm=bm25(tokens).get_scores(qt)
            if retrieval_mode!='semantic':ranks.append(('bm25',[docs[i]['id'] for i in sorted(range(len(docs)),key=lambda i:bm[i],reverse=True)
                if bm[i]>0 and set(tokens[i])&set(qt)][:80]))
            vectors=[r for r in text_rows if r['evidence_id'] in all_ids]
            if vectors and retrieval_mode!='bm25':
                q=self._load_text().encode([query],normalize_embeddings=True)[0]
                matrix=np.stack([np.frombuffer(r['vector'],dtype='<f4') for r in vectors])
                if matrix.shape[1]!=len(q):raise ValueError('Text vector model/dimension mismatch.')
                values=matrix@q
                order=np.argsort(-values)[:80]
                ranks.append(('text',[vectors[i]['evidence_id'] for i in order if values[i]>=0.18]))
                scores.update({vectors[i]['evidence_id']:float(values[i]) for i in order})
        if frame_rows and retrieval_mode!='bm25':
            frame_rows=[r for r in frame_rows if (not source_id or r['source_id']==source_id)
                and (allowed_source_ids is None or r['source_id'] in allowed_source_ids)]
            if frame_rows:
                model,processor=self._load_clip()
                with torch.inference_mode():
                    q=model.get_text_features(**processor(text=[query],return_tensors='pt',padding=True,truncation=True))
                    if hasattr(q,'pooler_output'):q=q.pooler_output
                    q=torch.nn.functional.normalize(q.float(),dim=-1).numpy()[0]
                matrix=np.stack([np.frombuffer(r['vector'],dtype='<f2').astype(np.float32) for r in frame_rows])
                values=matrix@q;order=np.argsort(-values)
                chosen=[];times={}
                for i in order:
                    r=frame_rows[i]
                    if any(abs(r['seconds']-t)<2 for t in times.get(r['source_id'],[])):continue
                    chosen.append(r['frame_id']);times.setdefault(r['source_id'],[]).append(r['seconds'])
                    scores[r['frame_id']]=float(values[i])
                    if len(chosen)>=80:break
                # Merge a frame vote into its stored visual passage before RRF.
                # Raw frame IDs cannot answer questions or be quoted as captions.
                canonical=[]
                for fid in chosen:
                    frame=self.evidence(fid)
                    nearby=[d for d in docs if d['source_id']==frame['source_id'] and d['kind']=='visual' and abs(d['start']-frame['start'])<=1.1]
                    if nearby:
                        pid=min(nearby,key=lambda d:abs(d['start']-frame['start']))['id']
                        if pid not in canonical:canonical.append(pid)
                if canonical:ranks.append(('frame',canonical))
        fused={}
        # Text semantic relevance is primary; lexical and CLIP votes are supporting
        # signals. Explicit screen-text questions should retrieve readable evidence.
        import re
        screen=bool(re.search(r'\b(on.?screen|written|displayed|subtitle|caption|overlay)\b',query,re.I))
        visual=bool(re.search(r'\b(colou?r|wear|wearing|looks?|holding|gesture|hands|bowl|shape)\b',query,re.I))
        weights={'text':1.,'bm25':.15,'frame':.1 if visual else .05}
        for name,rank in ranks:
            for position,ident in enumerate(rank,1):
                weight=weights[name] if retrieval_mode=='hybrid' else (1. if name!='frame' else .25)
                if screen and doc_by_id.get(ident,{}).get('kind')=='speech':weight*=.35
                fused[ident]=fused.get(ident,0)+weight/(60+position)
        selected=[];times={}
        for ident in sorted(fused,key=fused.get,reverse=True):
            item=self.evidence(ident)
            if not item:continue
            item['text_similarity']=scores.get(ident)
            key=(item['source_id'],item['kind'])
            if any(abs(item['start']-t)<1 for t in times.get(key,[])):continue
            times.setdefault(key,[]).append(item['start'])
            item.update(rrf_score=fused[ident],similarity=scores.get(ident),candidate_only=True)
            selected.append(item)
            if len(selected)>=limit:break
        return {'query':query,'matches':selected,'mode':{'bm25':'BM25','semantic':'Text/frame vectors / RRF','hybrid':'BM25 + text/frame vectors / RRF'}[retrieval_mode],
            'warnings':['Retrieved candidates require answer verification. Frame similarity is not a factual description.',
                        'Frame PTS is measured; ASR word times, OCR and model descriptions are not human-verified.']}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('query');parser.add_argument('--directory',type=Path,default=OUT)
    parser.add_argument('--media',type=Path,default=MEDIA);parser.add_argument('--no-frames',action='store_true')
    args=parser.parse_args();print(json.dumps(CitationIndex(args.directory,args.media).search(args.query,include_frames=not args.no_frames),ensure_ascii=False,indent=2))
