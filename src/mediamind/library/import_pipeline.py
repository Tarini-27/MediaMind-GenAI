"""Incremental image/video preparation. No whole-video cloud upload or size cap."""
import base64,io,json,subprocess,time,hashlib
from pathlib import Path
from mediamind.library import dense_media as dense
from mediamind.provider import Config,OpenRouter
from mediamind.library.library_service import LibraryError
from mediamind.library.runtime_limits import GPU_SLOT


def prepare(library,sid,key,phase=lambda text,**kwargs:None):
    from mediamind.library.processing_timing import begin,finish
    begin(library,sid)
    try:
        result=_prepare(library,sid,key,phase)
        finish(library,sid,'complete');return result
    except BaseException:
        finish(library,sid,'failed');raise

def _prepare(library,sid,key,phase):
    from mediamind.library.processing_timing import stage as timed_stage
    with timed_stage(library,sid,1):
        import av,numpy as np
        from PIL import Image
        source=library.index.source(sid);meta=source['metadata'];path=library.media/source['filename']
        with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=source['sha256']:raise LibraryError('STALE_SOURCE','Original media changed; import the new file before processing.')
        selected=[];frames=[];directory=library.directory/'staging'/sid;directory.mkdir(parents=True,exist_ok=True)
        phase('Reading media and selecting 1 FPS + scene changes',step=1)
        if meta['media_type']=='image':
            with Image.open(path) as image:
                image=image.convert('RGB');width,height=image.size;target=directory/'f0.png'
                image.thumbnail((960,960));image.save(target)
            frames=[(sid+':f0',sid,0,0,'1',0.,width,height)];selected=[(sid+':f0',0.,target)]
        else:
            next_time=0.;last=None;interval=1./max(.01,float(library.config.get('frame_fps',1.)))
            with av.open(str(path)) as container:
                for i,frame in enumerate(container.decode(video=0)):
                    if frame.pts is None:raise LibraryError('DECODE_ERROR','Video is missing source timestamps.')
                    stamp=float(frame.pts*frame.time_base);fid=sid+':f'+str(i)
                    frames.append((fid,sid,i,frame.pts,str(frame.time_base),stamp,frame.width,frame.height))
                    thumb=frame.reformat(width=32,height=32,format='gray').to_ndarray().astype(np.float32)
                    change=last is not None and float(np.abs(last-thumb).mean())/255>float(library.config.get('scene_change_threshold',.18));last=thumb
                    if i%30==0:phase(f'Reading video: {i+1} frames decoded, {len(selected)} selected',step=1,completed=i+1,total=None)
                    due=stamp+1e-6>=next_time
                    if not due and not change:continue
                    # Scene changes add samples without moving the regular 1 FPS grid.
                    if due:next_time=(int((stamp+1e-6)/interval)+1)*interval
                    image=frame.to_image();image.thumbnail((960,960));target=directory/(str(i)+'.png');image.save(target)
                    selected.append((fid,stamp,target))
        if not frames:raise LibraryError('DECODE_ERROR','No decodable image/video frames were found.')
        with library.db() as db:
            db.execute('DELETE FROM frames WHERE source_id=?',(sid,))
            db.executemany('INSERT INTO frames VALUES(?,?,?,?,?,?,?,?)',frames)
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from mediamind.library.visual_ingestion import prepare_visuals
    cancel=threading.Event();local_done=threading.Event()
    def visual_phase(text,**progress):
        if not local_done.is_set():text='Speech transcription + visual analysis in parallel'
        phase(text,**progress)
    # Cloud analysis overlaps local work. GPU-heavy ASR and CLIP stay sequential
    # so the laptop does not load two heavy inference jobs at once.
    def analyse_visuals():
        with timed_stage(library,sid,4):
            return prepare_visuals(library,sid,meta['media_type'],selected,key,visual_phase,cancel)
    with ThreadPoolExecutor(max_workers=1) as overlap:
        visual=overlap.submit(analyse_visuals) if key else None
        try:
            phase('Speech transcription and word timestamps',step=2)
            with timed_stage(library,sid,2),GPU_SLOT:
                dense.speech(media=library.media,out=library.directory,source_ids={sid})
            with library.db() as db:
                speech=db.execute("SELECT status FROM stages WHERE source_id=? AND stage='speech'",(sid,)).fetchone()
            if not speech or speech['status']!='complete':raise LibraryError('TRANSCRIPTION_ERROR','Speech transcription failed. Retry preparation.',True)
            phase(f'Visual embeddings for {len(selected)} selected frames',step=3)
            with timed_stage(library,sid,3),GPU_SLOT:
                dense.frame_vectors(media=library.media,out=library.directory,source_ids={sid},frame_ids={r[0] for r in selected},frame_paths={r[0]:r[2] for r in selected})
            with library.db() as db:
                stage=db.execute("SELECT status FROM stages WHERE source_id=? AND stage='frame_embeddings'",(sid,)).fetchone()
            if not stage or stage['status']!='complete':raise LibraryError('INDEX_ERROR','Visual embedding failed; retry preparation.',True)
            local_done.set()
            if visual is not None:visual.result()
        except BaseException:
            cancel.set();raise
    if not key:raise LibraryError('KEY_REQUIRED','Local speech/frames prepared. Add your OpenRouter key and retry to finish visual descriptions and multilingual OCR.')
    client=OpenRouter(Config(extraction_model=library.config.get('media_model','google/gemini-3.1-flash-lite'),
        embedding_model=library.config.get('embedding_model','openai/text-embedding-3-small')),key)
    # Extraction is saved once at import, overlapping existing embedding work.
    # This does not change the 3 media workers or the 4-request visual semaphore.
    from mediamind.library.source_documents import build as build_document
    with ThreadPoolExecutor(max_workers=1) as document_pool:
        document=document_pool.submit(build_document,library,sid,key)
        _finish_embeddings(library,sid,key,client,phase,timed_stage)
        document.result()
    phase('Ready for retrieval',step=6,completed=1,total=1)

def _finish_embeddings(library,sid,key,client,phase,timed_stage):
    with timed_stage(library,sid,5):
        phase('Saving multilingual text embeddings',step=5)
        with GPU_SLOT:
            dense.text_vectors(out=library.directory,source_ids={sid})
        with library.db() as db:rows=db.execute('SELECT id,text,details FROM evidence WHERE source_id=? ORDER BY id',(sid,)).fetchall()
        from mediamind.library.embedding_cache import cloud_children
        cloud_children(library,rows,client,phase)
        from mediamind.library.context_chunks import build,embed_chunks,TEXT_MODEL
        phase('Building timestamped context chunks',step=5)
        build(library,source_ids={sid})
        with GPU_SLOT:
            embed_chunks(library,TEXT_MODEL,progress=lambda text:phase(text,step=5),source_ids={sid})
        embed_chunks(library,client.config.embedding_model,key,progress=lambda text:phase(text,step=5),source_ids={sid})
        from mediamind.library.retrieval_context import build as context_build,embed as context_embed
        phase('Embedding source and section context',step=5)
        context_build(library,{sid});context_embed(library,key,{sid})
    client.key=''
    with timed_stage(library,sid,6):
        from mediamind.library.index_integrity import require_text_indexes
        require_text_indexes(library,sid,(TEXT_MODEL,library.config.get('embedding_model','openai/text-embedding-3-small')))
        from mediamind.library.retrieval_context import require_ready
        require_ready(library,sid)
