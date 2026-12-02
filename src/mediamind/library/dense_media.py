"""Current speech, frame and text embedding stages."""
import argparse,hashlib,json,math,sqlite3,subprocess,time
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'data/citation-index'
MEDIA=OUT/'media'
CLIP_MODEL='openai/clip-vit-base-patch32'
WHISPER_MODEL='mlx-community/whisper-large-v3-turbo'


def database(out=None):
    out=out or OUT
    out.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(out/'evidence.sqlite3',timeout=60)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript('''
      CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY,filename TEXT,sha256 TEXT,metadata TEXT);
      CREATE TABLE IF NOT EXISTS frames(id TEXT PRIMARY KEY,source_id TEXT,frame_index INTEGER,
        pts INTEGER,time_base TEXT,seconds REAL,width INTEGER,height INTEGER);
      CREATE INDEX IF NOT EXISTS frame_source_time ON frames(source_id,seconds);
      CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY,source_id TEXT,kind TEXT,start REAL,end REAL,
        text TEXT,method TEXT,details TEXT);
      CREATE INDEX IF NOT EXISTS evidence_source_time ON evidence(source_id,start);
      CREATE TABLE IF NOT EXISTS frame_vectors(frame_id TEXT PRIMARY KEY,model TEXT,dimensions INTEGER,vector BLOB);
      CREATE TABLE IF NOT EXISTS ocr_frames(frame_id TEXT PRIMARY KEY,source_id TEXT,observations TEXT);
      CREATE TABLE IF NOT EXISTS text_vectors(evidence_id TEXT,model TEXT,dimensions INTEGER,vector BLOB,
        PRIMARY KEY(evidence_id,model));
      CREATE TABLE IF NOT EXISTS stages(source_id TEXT,stage TEXT,status TEXT,details TEXT,
        PRIMARY KEY(source_id,stage));
    ''')
    return db

def stage(db,sid,name,status,details):
    db.execute('INSERT OR REPLACE INTO stages VALUES(?,?,?,?)',(sid,name,status,json.dumps(details)))
    db.commit()

def speech(media=MEDIA,out=OUT,limit=0,source_ids=None):
    db=database(out);count=0
    for source in db.execute('SELECT * FROM sources ORDER BY filename').fetchall():
        sid=source['id'];meta=json.loads(source['metadata']);path=media/source['filename']
        if source_ids is not None and sid not in source_ids:continue
        previous=db.execute("SELECT status FROM stages WHERE source_id=? AND stage='speech'",(sid,)).fetchone()
        if previous and previous['status']=='complete':continue
        if limit and count>=limit:break
        count+=1;started=time.monotonic()
        stage(db,sid,'speech','processing',{'model':WHISPER_MODEL})
        try:
            if meta.get('media_type')=='image' or meta.get('mime','').startswith('image/') or meta.get('has_audio') is False:
                stage(db,sid,'speech','complete',{'model':'not_applicable','segments':0,'reason':'Source has no audio stream.'})
                print('SPEECH SILENT',path.name,flush=True);continue
            # Probe older imports that have no has_audio metadata before loading ASR.
            import av
            with av.open(str(path)) as container:has_audio=bool(container.streams.audio)
            if not has_audio:
                stage(db,sid,'speech','complete',{'segments':0,'reason':'Source has no audio stream.'})
                continue
            import imageio_ffmpeg,numpy as np
            from faster_whisper.vad import get_speech_timestamps,VadOptions
            from mediamind.library.speech_backend import transcribe
            raw=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(path),
                '-vn','-ac','1','-ar','16000','-f','f32le','pipe:1'],capture_output=True,check=True).stdout
            audio=np.frombuffer(raw,dtype=np.float32).copy()
            activity=get_speech_timestamps(audio,VadOptions(min_speech_duration_ms=150,min_silence_duration_ms=500),sampling_rate=16000)
            if not activity:
                stage(db,sid,'speech','complete',{'model':'vad_only','segments':0,'reason':'No speech activity detected; review if speech was expected.'})
                print('SPEECH NO ACTIVITY',path.name,flush=True);continue
            result,model=transcribe(audio,None if meta.get('language','auto')=='auto' else meta['language'],ROOT)
            rows=[];flagged=0
            for i,segment in enumerate(result.get('segments',[])):
                text=segment.get('text','').strip()
                start=float(segment['start']);end=min(float(segment['end']),len(audio)/16000)
                if not text or not 0<=start<end:continue
                # Drop segments that lie wholly outside detected speech, retaining review metadata.
                if not any(start<a['end']/16000 and end>a['start']/16000 for a in activity):continue
                words=[{'text':w['word'],'start':float(w['start']),'end':float(w['end']),
                    'probability':float(w.get('probability',0))} for w in segment.get('words',[])]
                uncertain=segment.get('avg_logprob',0)<-.7 or any(w['probability']<.6 for w in words)
                flagged+=int(uncertain)
                details={'language':result.get('language','en'),'words':words,'timestamp_quality':'asr_word_estimate',
                    'human_verified':False,'needs_review':bool(uncertain),'avg_logprob':segment.get('avg_logprob'),
                    'no_speech_probability':segment.get('no_speech_prob'),'vad_overlap':True}
                rows.append((sid+':speech:'+str(i),sid,'speech',start,end,text,model,json.dumps(details)))
            with db:
                db.execute("DELETE FROM evidence WHERE source_id=? AND kind='speech'",(sid,))
                db.executemany('INSERT OR REPLACE INTO evidence VALUES(?,?,?,?,?,?,?,?)',rows)
            result.pop('text',None)
            (out/'speech').mkdir(exist_ok=True)
            (out/'speech'/(sid+'.json')).write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
            stage(db,sid,'speech','complete',{'model':model,'segments':len(rows),
                'flagged_segments':flagged,'seconds':round(time.monotonic()-started,2),'human_verified':False})
            print('SPEECH',path.name,len(rows),'segments',flagged,'flagged',round(time.monotonic()-started,1),'sec',flush=True)
        except Exception as error:
            stage(db,sid,'speech','failed',{'error':type(error).__name__})
            print('SPEECH FAILED',path.name,type(error).__name__,str(error)[:160],flush=True)
    db.close()

@lru_cache(maxsize=1)
def clip_resources(device):
    from transformers import CLIPModel,CLIPProcessor
    local=ROOT/'data/models/clip-vit-base-patch32'
    return (CLIPModel.from_pretrained(local,local_files_only=True).to(device).eval(),
        CLIPProcessor.from_pretrained(local,local_files_only=True))

@lru_cache(maxsize=1)
def text_resources(device):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(str(ROOT/'data/models/multilingual-minilm'),device=device,local_files_only=True)

def frame_vectors(media=MEDIA,out=OUT,limit=0,batch_size=48,source_ids=None,frame_ids=None,frame_paths=None):
    import av,numpy as np,torch
    from PIL import Image
    device='mps' if torch.backends.mps.is_available() else 'cpu'
    model=processor=None
    db=database(out);count=0
    for source in db.execute('SELECT * FROM sources ORDER BY filename').fetchall():
        sid=source['id'];path=media/source['filename']
        if source_ids is not None and sid not in source_ids:continue
        expected=db.execute('SELECT count(*) FROM frames WHERE source_id=?',(sid,)).fetchone()[0]
        cached={r[0] for r in db.execute('SELECT frame_id FROM frame_vectors WHERE model=? AND frame_id LIKE ?',(CLIP_MODEL,sid+':f%'))}
        if frame_ids is not None:
            expected=sum(1 for fid in frame_ids if fid.startswith(sid+':f'))
            cached &= set(frame_ids)
        if expected and len(cached)==expected:
            stage(db,sid,'frame_embeddings','complete',{'model':CLIP_MODEL,'frames':len(cached),
                'scope':'selected frames' if frame_ids is not None else 'every decoded frame'})
            continue
        if limit and count>=limit:break
        count+=1;images=[];ids=[];started=time.monotonic();last_log=0
        stage(db,sid,'frame_embeddings','processing',{'model':CLIP_MODEL,'expected_frames':expected})
        def flush():
            nonlocal images,ids,model,processor
            if not images:return
            if model is None:model,processor=clip_resources(device)
            inputs=processor(images=images,return_tensors='pt').to(device)
            with torch.inference_mode():
                vectors=model.get_image_features(**inputs)
                if hasattr(vectors,'pooler_output'):vectors=vectors.pooler_output
                vectors=torch.nn.functional.normalize(vectors.float(),dim=-1).cpu().numpy()
            if not np.isfinite(vectors).all():raise ValueError('Nonfinite frame embeddings.')
            with db:
                db.executemany('INSERT OR REPLACE INTO frame_vectors VALUES(?,?,?,?)',
                    [(ident,CLIP_MODEL,len(v),v.astype('<f2').tobytes()) for ident,v in zip(ids,vectors)])
            cached.update(ids);images=[];ids=[]
        try:
            if frame_paths is not None:
                for ident,image_path in frame_paths.items():
                    if not ident.startswith(sid+':f') or ident in cached:continue
                    with Image.open(image_path) as image:images.append(image.convert('RGB'))
                    ids.append(ident)
                    if len(images)>=batch_size:flush()
                flush()
            else:
                with av.open(str(path)) as container:
                    for index,frame in enumerate(container.decode(video=0)):
                        ident=sid+':f'+str(index)
                        if frame_ids is not None and ident not in frame_ids:continue
                        if ident in cached:continue
                        images.append(frame.to_image());ids.append(ident)
                        if len(images)>=batch_size:flush()
                    flush()
            if len(cached)!=expected:raise ValueError('Decoded frame coverage mismatch.')
            stage(db,sid,'frame_embeddings','complete',{'model':CLIP_MODEL,'frames':len(cached),'device':device,
                'seconds':round(time.monotonic()-started,2),'scope':'selected frames: 1fps + scene changes' if frame_ids is not None else 'every decoded frame, no temporal sampling'})
            print('FRAMES DONE',path.name,len(cached),round(time.monotonic()-started,1),'sec',flush=True)
        except Exception as error:
            stage(db,sid,'frame_embeddings','failed',{'error':type(error).__name__})
            print('FRAMES FAILED',path.name,type(error).__name__,str(error)[:180],flush=True)
    db.close()

def text_vectors(out=OUT,source_ids=None):
    import torch
    from mediamind.library.embedding_cache import pending,save
    name='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
    db=database(out)
    try:
        rows=db.execute('SELECT id,text,details,source_id FROM evidence ORDER BY id').fetchall()
        if source_ids is not None:rows=[r for r in rows if r['source_id'] in source_ids]
        work=pending(db,rows,name);db.commit()
        if not work:return
        model=text_resources('mps' if torch.backends.mps.is_available() else 'cpu')
        for start in range(0,len(work),64):
            batch=work[start:start+64]
            vectors=model.encode([text for _,text,_ in batch],batch_size=32,normalize_embeddings=True,show_progress_bar=False)
            with db:save(db,batch,name,vectors)
            print('TEXT EMBEDDINGS',min(start+64,len(work)),'/',len(work),flush=True)
    finally:db.close()
