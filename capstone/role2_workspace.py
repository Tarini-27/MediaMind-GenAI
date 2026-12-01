"""Import-first Role 2 workspace. Media uploads stream to disk without a size cap."""
import asyncio,hashlib,json,mimetypes,os,threading,time,uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from fastapi import FastAPI,Request
from fastapi.responses import FileResponse,JSONResponse
from . import dense_media as dense
from .library_service import Library,LibraryError

STATIC=Path(__file__).resolve().parents[1]/'static'
_key='';_threads=[];_stop=threading.Event();_wake=threading.Event()

@lru_cache(maxsize=1)
def library():return Library()

def update(lib,sid,status,error=''):
    with lib.db() as db:
        db.execute('UPDATE workspace_sources SET status=?,error=? WHERE source_id=?',(status,error,sid))
        if status=='queued':db.execute('DELETE FROM workspace_progress WHERE source_id=?',(sid,))
        elif status=='ready':db.execute('INSERT OR REPLACE INTO workspace_progress VALUES(?,?)',(sid,json.dumps({'stage':'Ready for retrieval','step':6,'steps':6,'completed':1,'total':1})))
        db.execute('UPDATE workspace_uploads SET status=?,error=? WHERE source_id=?',(status,error,sid))

def processing_paused(lib):return (lib.directory/'PROCESSING_PAUSED').exists()

def require_processing(lib):
    if processing_paused(lib):raise LibraryError('PROCESSING_PAUSED','Processing is stopped at your request. Resume before uploading or retrying.')

def active_uploads(db):
    incoming=db.execute("SELECT count(*) FROM workspace_uploads WHERE status='uploading'").fetchone()[0]
    preparing=db.execute("SELECT count(*) FROM workspace_sources WHERE deleted=0 AND status IN ('queued','processing')").fetchone()[0]
    return incoming+preparing

def claim_next(lib):
    # Atomic claim prevents three workers from starting the same source.
    with lib.db() as db:
        db.execute('BEGIN IMMEDIATE')
        if processing_paused(lib):return None
        row=db.execute("SELECT source_id FROM workspace_sources WHERE deleted=0 AND status='queued' ORDER BY saved LIMIT 1").fetchone()
        if not row:return None
        sid=row['source_id']
        db.execute("UPDATE workspace_sources SET status='processing',error='' WHERE source_id=?",(sid,))
        db.execute("UPDATE workspace_uploads SET status='processing',error='' WHERE source_id=?",(sid,))
        return sid

def worker():
    from .import_pipeline import prepare
    while not _stop.is_set():
        lib=library()
        if processing_paused(lib):_wake.wait(1);_wake.clear();continue
        sid=claim_next(lib)
        if not sid:_wake.wait(1);_wake.clear();continue
        def phase(text,step=1,completed=None,total=None):
            if not lib.entry(sid):raise LibraryError('PROCESSING_CANCELLED','This media was removed; remaining work stopped.')
            payload={'stage':text,'step':step,'steps':6,'completed':completed,'total':total}
            with lib.db() as db:
                db.execute('INSERT OR REPLACE INTO workspace_progress VALUES(?,?)',(sid,json.dumps(payload)))
        key=_key or os.environ.get('OPENROUTER_API_KEY','')
        try:prepare(lib,sid,key,phase);update(lib,sid,'ready')
        except LibraryError as e:update(lib,sid,'needs_key' if e.code=='KEY_REQUIRED' else 'failed',str(e))
        except Exception as e:
            message=str(e).replace(key,'[redacted]') if isinstance(e,ValueError) else 'Processing failed. Original retained; retry after checking the connection and local processing tools.'
            update(lib,sid,'failed',message[:500])

@asynccontextmanager
async def lifespan(app):
    global _threads
    lib=library();lib.adopt_existing()
    with lib.db() as db:
        db.execute("UPDATE workspace_sources SET status='queued' WHERE status='processing'",())
        db.execute("UPDATE workspace_uploads SET status='interrupted',error='Upload interrupted; select the file again.' WHERE status='uploading'",())
    _stop.clear();_threads=[threading.Thread(target=worker,daemon=True,name='media-worker-'+str(i+1)) for i in range(3)]
    for thread in _threads:thread.start()
    yield
    _stop.set();_wake.set()
    for thread in _threads:thread.join(timeout=1)

api=FastAPI(title='MediaMind Role 2',version='1.0',lifespan=lifespan)

@api.middleware('http')
async def local_boundary(request,call_next):
    if request.url.hostname not in {'127.0.0.1','localhost','testserver'}:return JSONResponse({'error':'Local workspace only.'},403)
    if request.headers.get('origin') and request.headers['origin']!=str(request.base_url).rstrip('/'):
        return JSONResponse({'error':'Cross-origin request rejected.'},403)
    if request.method in ('POST','PUT','DELETE') and request.headers.get('x-app-request')!='1':
        return JSONResponse({'error':'Application request header required.'},403)
    # No body buffering and no Content-Length ceiling: media PUTs stay streamed.
    response=await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
        'Content-Security-Policy':"default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'"})
    return response

@api.exception_handler(LibraryError)
async def library_error(request,error):
    return JSONResponse({'error':str(error),'code':error.code,'retryable':error.retryable},404 if error.code=='NOT_FOUND' else 403 if error.code=='PERMISSION_DENIED' else 400)

@api.get('/')
def home():return FileResponse(STATIC/'role2-workspace.html')

@api.get('/role2-workspace.js')
def script():return FileResponse(STATIC/'role2-workspace.js',media_type='application/javascript')

@api.get('/role2-workspace.css')
def css():return FileResponse(STATIC/'role2-workspace.css',media_type='text/css')

@api.get('/health')
def health():return {'status':'ok','workspace':'role2','upload_size_cap':None}

@api.get('/api/state')
def state():
    lib=library()
    with lib.db() as db:
        uploads=[dict(r) for r in db.execute('SELECT * FROM workspace_uploads ORDER BY created DESC',())]
        collections=[dict(r) for r in db.execute('SELECT id,name FROM workspace_collections ',())]
        progress={r['source_id']:json.loads(r['payload']) for r in db.execute('SELECT * FROM workspace_progress')}
    sources=lib.list_sources()
    from .processing_timing import summary
    for source in sources:
        sid=source['source_id'];source['progress']=progress.get(sid)
        metadata=lib.index.source(sid);details=metadata['metadata']
        duration=details.get('duration_seconds')
        if duration is None and details.get('media_type')=='video':
            try:
                import av
                with av.open(str(lib.media/metadata['filename'])) as container:duration=float(container.duration/av.time_base) if container.duration is not None else None
                if duration is not None:
                    details['duration_seconds']=duration
                    with lib.db() as db:db.execute('UPDATE sources SET metadata=? WHERE id=?',(json.dumps(details),sid))
            except (OSError,ValueError):pass
        source['duration_seconds']=duration;source['media_type']=details.get('media_type');source['timing']=summary(lib,sid)
    return {'sources':sources,'uploads':uploads,'collections':collections,'categories':lib.categories(),
        'connected':bool(_key or os.environ.get('OPENROUTER_API_KEY')),'upload_size_cap':None,'processing_paused':processing_paused(lib),'max_upload_files':3,'media_processing_workers':3,'global_visual_requests':4}

@api.post('/api/connection')
def connection(d:dict):
    global _key
    value=d.get('api_key','')
    if not isinstance(value,str) or len(value)>300:raise LibraryError('INVALID_INPUT','Invalid key field.')
    _key=value.strip()
    library()._embedding_key=_key
    return {'connected':bool(_key)}

@api.post('/api/collections')
def create_collection(d:dict):return {'id':library().collection(d.get('name',''))}

@api.post('/api/uploads')
def begin_upload(d:dict):
    lib=library();require_processing(lib);filename=Path(str(d.get('filename',''))).name[:250]
    if not filename:raise LibraryError('INVALID_INPUT','Filename required.')
    collection=str(d.get('collection_id',''))
    with lib.db() as db:
        db.execute('BEGIN IMMEDIATE')
        active=active_uploads(db)
        if active>=3:raise LibraryError('UPLOAD_LIMIT','Up to 3 unfinished uploads at a time. Wait for one to finish before adding more.',True)
        if collection and not db.execute('SELECT 1 FROM workspace_collections WHERE id=?',(collection,)).fetchone():raise LibraryError('NOT_FOUND','Collection not found.')
        ident=uuid.uuid4().hex
        db.execute('INSERT INTO workspace_uploads(id,filename,category,collection_id,language,status,created) VALUES(?,?,?,?,?,?,?)',
            (ident,filename,str(d.get('category','other'))[:80],collection,
             d.get('language') if d.get('language') in ('auto','en','hi','mr') else 'auto','uploading',time.time()))
    return {'upload_id':ident}

@api.put('/api/uploads/{ident}/content')
async def upload_content(ident:str,request:Request):
    lib=library();require_processing(lib)
    with lib.db() as db:row=db.execute('SELECT * FROM workspace_uploads WHERE id=?',(ident,)).fetchone()
    if not row or row['status']!='uploading':raise LibraryError('NOT_FOUND','Active upload not found.')
    temporary=lib.directory/'uploads';temporary.mkdir(exist_ok=True);path=temporary/(ident+'.part')
    total=0;digest=hashlib.sha256()
    try:
        with path.open('wb') as stream:
            async for chunk in request.stream():
                await asyncio.to_thread(stream.write,chunk);digest.update(chunk);total+=len(chunk)
        upload_finished=time.time()
        if not total:raise LibraryError('INVALID_MEDIA','Empty file.')
        from PIL import Image,UnidentifiedImageError
        try:
            with Image.open(path) as image:
                actual_mime=Image.MIME.get(image.format,'application/octet-stream');image.verify()
            kind='image';audio=False;duration=None
        except (UnidentifiedImageError,OSError):
            import av
            try:
                with av.open(str(path)) as container:
                    if not container.streams.video:raise ValueError()
                    audio=bool(container.streams.audio)
                    duration=float(container.duration/av.time_base) if container.duration is not None else None
                kind='video';actual_mime=mimetypes.guess_type(row['filename'])[0] or 'video/mp4'
            except Exception:raise LibraryError('INVALID_MEDIA','This file cannot be decoded as an image or video.') from None
        sid='s_'+digest.hexdigest();existing=lib.index.source(sid)
        filename=existing['filename'] if existing else sid+(Path(row['filename']).suffix.lower() or ('.png' if kind=='image' else '.mp4'))
        target=lib.media/filename
        if target.exists():path.unlink()
        else:path.replace(target)
        with lib.db() as db:
            if not existing:db.execute('INSERT INTO sources VALUES(?,?,?,?)',(sid,filename,digest.hexdigest(),json.dumps({'media_type':kind,'has_audio':audio,'language':row['language'],'mime':actual_mime,'duration_seconds':duration,'original_filename':row['filename']})))
            owner=lib.entry(sid,True);ready=bool(owner and owner['status'] in ('ready','local_ready'))
            status='ready' if ready else 'queued'
            db.execute("INSERT INTO workspace_sources(source_id,title,category,saved,status) VALUES(?,?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET deleted=0,status=CASE WHEN workspace_sources.status IN ('ready','local_ready','processing') THEN workspace_sources.status ELSE 'queued' END",
                (sid,row['filename'],row['category'],time.time(),status))
            db.execute('UPDATE workspace_uploads SET source_id=?,bytes=?,status=? WHERE id=?',(sid,total,status,ident))
            if not owner or owner['status'] not in ('ready','local_ready','processing','queued'):
                db.execute("INSERT OR REPLACE INTO workspace_processing_time(source_id,uploaded_at,queued_at,status) VALUES(?,?,?,?)",(sid,upload_finished,time.time(),'queued'))
            if row['collection_id']:db.execute('INSERT OR IGNORE INTO workspace_memberships VALUES(?,?)',(sid,row['collection_id']))
        _wake.set();return {'source_id':sid,'bytes':total,'status':status,'duplicate':bool(existing)}
    except BaseException as error:
        path.unlink(missing_ok=True)
        with lib.db() as db:db.execute("UPDATE workspace_uploads SET status='failed',bytes=?,error='Upload failed or was interrupted; retry the file.' WHERE id=?",(total,ident))
        if isinstance(error,LibraryError):raise
        if isinstance(error,OSError):raise LibraryError('UPLOAD_IO_ERROR','Could not write the upload; check available disk space.',True) from None
        raise

@api.post('/api/sources/{sid}/retry')
def retry(sid:str):
    lib=library();require_processing(lib)
    with lib.db() as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT status FROM workspace_sources WHERE source_id=? AND deleted=0',(sid,)).fetchone()
        if not row:raise LibraryError('NOT_FOUND','Source not found.')
        if row['status'] in ('queued','processing'):return {'queued':True}
        if active_uploads(db)>=3:raise LibraryError('UPLOAD_LIMIT','Up to 3 unfinished files at a time. Wait for one to finish.',True)
        db.execute("UPDATE workspace_sources SET status='queued',error='' WHERE source_id=?",(sid,))
        db.execute('DELETE FROM workspace_progress WHERE source_id=?',(sid,))
        db.execute("UPDATE workspace_uploads SET status='queued',error='' WHERE source_id=?",(sid,))
    _wake.set();return {'queued':True}

@api.get('/media/{sid}')
def media(sid:str):
    lib=library()
    if not lib.entry(sid):raise LibraryError('NOT_FOUND','Source not found.')
    source=lib.index.source(sid);path=lib.media/source['filename']
    if not path.is_file():raise LibraryError('NOT_FOUND','Source file missing.')
    return FileResponse(path,media_type=source['metadata'].get('mime') or mimetypes.guess_type(path.name)[0])

@api.post('/api/search_passages')
def search(d:dict):
    from .passage_contract import SearchResult
    fields={k:d[k] for k in ('query','category','collection_id','after','before','defenses','modality','rerank') if k in d}
    fields.setdefault('query','')
    return SearchResult(data=library().search_passages(**fields))

@api.get('/api/passages/{pid:path}')
def passage(pid:str):
    from .passage_contract import PassageResult,PassageData
    result=library().passage(pid)
    if not result:return PassageResult(ok=False,code='NOT_FOUND',error='Passage not found.')
    return PassageResult(data=PassageData(passage=result))


@api.get('/api/sources/{sid}/evidence')
def inspect_evidence(sid:str,offset:int=0,kind:str='all'):
    lib=library();entry=lib.entry(sid)
    if not entry:raise LibraryError('NOT_FOUND','Source not found.')
    if offset<0 or kind not in ('all','speech','ocr','visual'):raise LibraryError('INVALID_INPUT','Invalid evidence filter.')
    with lib.db() as db:
        counts={r['kind']:r['n'] for r in db.execute('SELECT kind,count(*) n FROM evidence WHERE source_id=? GROUP BY kind',(sid,))}
        sql='FROM evidence WHERE source_id=?';args=[sid]
        if kind!='all':sql+=' AND kind=?';args.append(kind)
        total=db.execute('SELECT count(*) '+sql,args).fetchone()[0]
        rows=[dict(r) for r in db.execute('SELECT * '+sql+' ORDER BY start,id LIMIT 50 OFFSET ?',args+[offset])]
        for row in rows:
            row['details']=json.loads(row['details'])
            row['embeddings']=[dict(v) for v in db.execute('SELECT model,dimensions FROM text_vectors WHERE evidence_id=?',(row['id'],))]
        frame_count=db.execute('SELECT count(*) FROM frames WHERE source_id=?',(sid,)).fetchone()[0]
        visual_vectors=db.execute('SELECT count(*) FROM frame_vectors WHERE frame_id IN (SELECT id FROM frames WHERE source_id=?)',(sid,)).fetchone()[0]
        models=[dict(r) for r in db.execute('SELECT model,dimensions,count(*) passages FROM text_vectors WHERE evidence_id IN (SELECT id FROM evidence WHERE source_id=?) GROUP BY model,dimensions',(sid,))]
    return {'source_id':sid,'title':entry['title'],'status':entry['status'],'retrieval_ready':entry['status'] in ('ready','local_ready'),
        'source_version':lib.version(sid),'media_url':'/media/'+sid,'counts':counts,'recorded_frames':frame_count,
        'visual_embedding_count':visual_vectors,'text_embedding_models':models,'passages':rows,'total':total,'offset':offset,'limit':50}

@api.get('/api/sources/{sid}/chunks')
def source_chunks(sid:str):
    lib=library()
    if not lib.entry(sid):raise LibraryError('NOT_FOUND','Source not found.')
    from .context_chunks import tables
    tables(lib)
    with lib.db() as db:
        rows=[dict(r) for r in db.execute('SELECT * FROM rag_chunks WHERE source_id=? ORDER BY start,kind',(sid,))]
        for r in rows:
            r['members']=json.loads(r['members'])
            r['embeddings']=[dict(v) for v in db.execute('SELECT model,dimensions FROM chunk_vectors WHERE chunk_id=?',(r['id'],))]
    version=lib.version(sid);rows=[r for r in rows if r['source_version']==version]
    return {'source_id':sid,'chunks':rows,'count':len(rows),'citation_policy':'Parent chunks help rank original evidence; original passage IDs remain the citations.'}


@api.post('/api/sources/{sid}/delete')
def delete_media(sid:str):
    lib=library()
    if not lib.entry(sid):raise LibraryError('NOT_FOUND','Source not found.')
    result=lib.mutate(sid,'soft_delete')
    with lib.db() as db:
        db.execute("UPDATE workspace_uploads SET status='removed',error='Removed by user.' WHERE source_id=? AND status IN ('uploading','queued','processing')",(sid,))
    return {**result,'removed':True,'original_retained':True}


@api.post('/api/categories')
def create_category(d:dict):
    name=library().add_category(d.get('name'))
    return {'category':name,'categories':library().categories()}


@api.get('/api/memory')
def read_memory():
    from . import storage
    storage.init()
    return {'preferences':storage.memory()}

@api.post('/api/memory')
def write_memory(d:dict):
    from . import storage
    from .memory import PersistentStore
    storage.init()
    if d.get('action')=='delete':
        storage.delete_memory()
        PersistentStore().delete(('local','preferences'),'current')
        return {'preferences':{}}
    try:return {'preferences':storage.set_memory(d.get('key'),d.get('value'),d.get('consent') is True)}
    except ValueError as error:raise LibraryError('INVALID_INPUT',str(error)) from None
