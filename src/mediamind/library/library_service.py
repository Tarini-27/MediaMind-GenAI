"""Single-library Role 2 store and typed retrieval adapter. No accounts or roles."""
from contextlib import contextmanager
from datetime import datetime,timezone
import hashlib,json,os,shutil,sqlite3,time,uuid
from pathlib import Path
from mediamind.library import dense_media as dense
from mediamind.library.citation_search import CitationIndex
from mediamind.library.passage_contract import Passage,RankedPassage,SearchData,SearchInput
from mediamind.security.policy import INJECTION,scrub

class LibraryError(ValueError):
    def __init__(self,code,message,retryable=False):
        super().__init__(message);self.code=code;self.retryable=retryable

class Library:
    def __init__(self,directory=None):
        self.directory=Path(directory or os.environ.get('CITATION_INDEX_DIR',str(dense.OUT)))
        config=Path(os.environ.get('ROLE2_WORKSPACE_CONFIG',str(dense.ROOT/'config/workspace.json')))
        self.config=json.loads(config.read_text()) if config.is_file() else {'retrieval_mode':'hybrid'}
        self.media=self.directory/'media';self.media.mkdir(parents=True,exist_ok=True)
        db=dense.database(self.directory);db.close()
        with self.db() as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS workspace_sources(source_id TEXT PRIMARY KEY,title TEXT,category TEXT,
                saved REAL,deleted INTEGER DEFAULT 0,status TEXT DEFAULT 'ready',error TEXT DEFAULT '');
              CREATE TABLE IF NOT EXISTS workspace_progress(source_id TEXT PRIMARY KEY,payload TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS workspace_categories(name TEXT PRIMARY KEY);
              CREATE TABLE IF NOT EXISTS workspace_category_schemas(name TEXT PRIMARY KEY,payload TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS workspace_collections(id TEXT PRIMARY KEY,name TEXT UNIQUE);
              CREATE TABLE IF NOT EXISTS workspace_memberships(source_id TEXT,collection_id TEXT,
                PRIMARY KEY(source_id,collection_id));
              CREATE TABLE IF NOT EXISTS workspace_uploads(id TEXT PRIMARY KEY,filename TEXT,
                category TEXT,collection_id TEXT,language TEXT,bytes INTEGER DEFAULT 0,
                status TEXT,source_id TEXT DEFAULT '',error TEXT DEFAULT '',created REAL);
            """)
        self.index=CitationIndex(self.directory,self.media)
        from mediamind.library.processing_timing import tables
        tables(self)

    @contextmanager
    def db(self):
        db=sqlite3.connect(self.directory/'evidence.sqlite3',timeout=30);db.row_factory=sqlite3.Row
        try:
            yield db;db.commit()
        except Exception:db.rollback();raise
        finally:db.close()

    def adopt_existing(self,source_media=None):
        source_media=Path(source_media or dense.MEDIA)
        with self.db() as db:
            for r in db.execute('SELECT * FROM sources').fetchall():
                if db.execute('SELECT 1 FROM workspace_sources WHERE source_id=?',(r['id'],)).fetchone():continue
                original=source_media/r['filename'];target=self.media/r['filename']
                if not original.is_file() and not target.is_file():continue
                if not target.exists():
                    try:os.link(original,target)
                    except OSError:shutil.copy2(original,target)
                meta=json.loads(r['metadata'])
                meta.setdefault('media_type','image' if Path(r['filename']).suffix.lower() in ('.png','.jpg','.jpeg','.webp') else 'video')
                meta.setdefault('language','en')
                db.execute('UPDATE sources SET metadata=? WHERE id=?',(json.dumps(meta),r['id']))
                db.execute('INSERT INTO workspace_sources(source_id,title,category,saved,status) VALUES(?,?,?,?,?)',
                    (r['id'],meta.get('title',r['filename']),meta.get('topic','other'),time.time(),'local_ready'))

    def categories(self):
        with self.db() as db:
            names={r[0] for r in db.execute('SELECT name FROM workspace_categories')}
            names.update(r[0] for r in db.execute('SELECT DISTINCT category FROM workspace_sources WHERE deleted=0') if r[0])
        names.update(('other','food','travel','learning','lifestyle','fitness'))
        names={'food' if name.casefold() in ('recipe','recipes') else name for name in names}
        return sorted(names,key=lambda name:(name!='other',name))

    def category_schema(self,name):
        from mediamind.library.category_schemas import BUILTINS,DEFAULT
        name='food' if name.casefold() in ('recipe','recipes') else name
        with self.db() as db:row=db.execute('SELECT payload FROM workspace_category_schemas WHERE name=?',(name,)).fetchone()
        return json.loads(row[0]) if row else json.loads(json.dumps(BUILTINS.get(name,DEFAULT)))

    def add_category(self,name,schema=None):
        if not isinstance(name,str):raise LibraryError('INVALID_INPUT','Category must be text.')
        name=' '.join(name.split()).strip().casefold()
        if name in ('recipe','recipes'):name='food'
        if not name or len(name)>60 or any(ord(ch)<32 for ch in name):raise LibraryError('INVALID_INPUT','Use a category name between 1 and 60 characters.')
        from mediamind.library.category_schemas import normalize,DEFAULT,BUILTINS
        try: definition=normalize(schema) if schema is not None else BUILTINS.get(name,DEFAULT)
        except ValueError as error:raise LibraryError('INVALID_INPUT',str(error)) from None
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            existing=db.execute('SELECT payload FROM workspace_category_schemas WHERE name=?',(name,)).fetchone()
            known=db.execute('SELECT 1 FROM workspace_categories WHERE name=? UNION SELECT 1 FROM workspace_sources WHERE category=? LIMIT 1',(name,name)).fetchone()
            if schema is not None and (existing or known or name in ('food','travel','fitness','learning','lifestyle','other')):
                raise LibraryError('INVALID_INPUT','This category already exists; use a new category name to define a schema.')
            db.execute('INSERT OR IGNORE INTO workspace_categories VALUES(?)',(name,))
            if not existing:db.execute('INSERT INTO workspace_category_schemas VALUES(?,?)',(name,json.dumps(definition)))
        return name

    def collection(self,name):
        name=str(name).strip()[:100]
        if not name:raise LibraryError('INVALID_INPUT','Collection name required.')
        with self.db() as db:
            r=db.execute('SELECT id FROM workspace_collections WHERE name=?',(name,)).fetchone()
            if r:return r['id']
            ident=uuid.uuid4().hex;db.execute('INSERT INTO workspace_collections VALUES(?,?)',(ident,name));return ident

    def entry(self,sid,include_deleted=False):
        with self.db() as db:r=db.execute('SELECT * FROM workspace_sources WHERE source_id=?',(sid,)).fetchone()
        return dict(r) if r and (include_deleted or not r['deleted']) else None

    def allowed(self,category='all',collection_id='',after=0,before=0):
        if category.casefold() in ('recipe','recipes'):category='food'
        with self.db() as db:
            rows=[dict(r) for r in db.execute('SELECT * FROM workspace_sources WHERE deleted=0')]
            members={r[0] for r in db.execute('SELECT source_id FROM workspace_memberships WHERE collection_id=?',(collection_id,))} if collection_id else None
        return {r['source_id']:r for r in rows if (category=='all' or r['category']==category)
            and r['status'] in ('ready','local_ready') and (members is None or r['source_id'] in members)
            and (not after or r['saved']>=after) and (not before or r['saved']<=before)}

    def version(self,sid):
        with self.db() as db:
            source=db.execute('SELECT sha256 FROM sources WHERE id=?',(sid,)).fetchone()
            rows=[dict(r) for r in db.execute('SELECT id,kind,start,end,text,method,details FROM evidence WHERE source_id=? ORDER BY id',(sid,))]
        return hashlib.sha256(json.dumps({'source_sha256':source['sha256'],'evidence':rows},sort_keys=True,ensure_ascii=False).encode()).hexdigest()

    def passage(self,pid,defenses=True):
        with self.db() as db:r=db.execute('SELECT * FROM evidence WHERE id=?',(pid,)).fetchone()
        if not r:return None
        owner=self.entry(r['source_id'])
        return self._materialize_passage(r,owner,self.index.source(r['source_id']),self.version(r['source_id']),defenses)

    def _materialize_passage(self,r,owner,source,version,defenses):
        if not owner or owner['status'] not in ('ready','local_ready'):return None
        if defenses and INJECTION.search(r['text']):return None
        meta=source['metadata']
        still=meta.get('media_type')=='image' or meta.get('mime','').startswith('image/')
        seconds=None if still else float(r['start'])
        stamp='' if seconds is None else f'{int(seconds)//60}:{int(seconds)%60:02d}'
        return Passage(id=r['id'],source_id=r['source_id'],title=scrub(owner['title']),text=scrub(r['text']),
            kind={'speech':'spoken','ocr':'visible_text','visual':'visual','provided_text':'provided_text'}[r['kind']],
            timestamp=stamp,seconds=seconds,timestamp_quality='not_available' if still else 'approximate_model_report',
            category=owner['category'],saved_at=datetime.fromtimestamp(owner['saved'],timezone.utc).isoformat(),
            source_version=version,media_url='/media/'+r['source_id'])

    def search_passages(self,query,category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal',rerank=True):
        try:SearchInput(query=query,category=category,collection_id=collection_id,after=after,before=before,defenses=defenses,modality=modality,rerank=rerank)
        except ValueError:raise LibraryError('INVALID_INPUT','Invalid retrieval input; check query, filters and modality.') from None
        if modality not in ('multimodal','transcript') or not isinstance(query,str) or not query.strip():
            raise LibraryError('INVALID_INPUT','Use a nonempty query and a valid modality.')
        if after<0 or before<0 or (after and before and before<after):raise LibraryError('INVALID_INPUT','Invalid date range.')
        allowed=self.allowed(category,collection_id,after,before)
        if not allowed:return SearchData(warnings=['No indexed sources match these filters.'])
        kinds={'speech','provided_text'} if modality=='transcript' else {'speech','ocr','visual','provided_text'}
        # The original passage IDs remain the public citation contract even
        # when larger context chunks supply retrieval features.
        try:
            from mediamind.library.context_chunks import tables,TEXT_MODEL,CLOUD
            from mediamind.library.retrieval_candidates import rank
            use_context=False
            if self.config.get('retrieval_backend')=='context':
                tables(self)
                with self.db() as db:
                    covered={r[0] for r in db.execute('SELECT DISTINCT source_id FROM rag_chunks')}
                use_context=set(allowed)<=covered
            if use_context:
                from mediamind.connection import current_key
                selected_model=self.config.get('retrieval_embedding_model',TEXT_MODEL)
                key=current_key()
                notice=[]
                try:hits=rank(self,query,set(allowed),kinds,self.config.get('retrieval_mode','semantic'),selected_model,key)
                except (ValueError,OSError) as error:
                    if selected_model==TEXT_MODEL:raise
                    selected_model=TEXT_MODEL
                    hits=rank(self,query,set(allowed),kinds,self.config.get('retrieval_mode','semantic'),selected_model)
                    notice.append('OpenRouter embedding unavailable; explicitly using local context embeddings.')
                matches=[]
                with self.db() as db:
                    ids=[h['id'] for h in hits]
                    evidence_rows={r['id']:dict(r) for r in db.execute('SELECT * FROM evidence WHERE id IN ('+','.join('?' for _ in ids)+')',ids)} if ids else {}
                for h in hits:
                    evidence=evidence_rows.get(h['id'])
                    if evidence:matches.append({**evidence,'details':json.loads(evidence['details']),'rrf_score':h['score'],'text_similarity':h['semantic_similarity']})
                raw={'matches':matches,'warnings':notice+['Context chunks aid retrieval; citations point to original evidence. Extraction remains unverified.'],
                    'mode':self.config.get('retrieval_mode','semantic')+' / context chunks / '+selected_model}
            else:
                raw=self.index.search(query,limit=20,include_frames=modality=='multimodal',
                    allowed_source_ids=set(allowed),evidence_kinds=kinds,retrieval_mode=self.config.get('retrieval_mode','hybrid'))
        except (TimeoutError,sqlite3.OperationalError):raise LibraryError('RETRIEVAL_ERROR','Retrieval timed out or the index is busy.',True) from None
        except (OSError,ImportError):raise LibraryError('INDEX_UNAVAILABLE','Required local index/model files are unavailable. Check setup before retrying.') from None
        except ValueError:raise LibraryError('INDEX_INCOMPATIBLE','The index/model configuration does not match the stored vectors.') from None
        warnings=list(raw['warnings']);items={};similarities={};contexts={h['id']:h.get('context','') for h in hits} if use_context else {}
        translations={h['id']:h['details'].get('english_translation','') for h in raw['matches'] if isinstance(h.get('details'),dict)}
        source_cache={};version_cache={}
        for hit in raw['matches']:
            pid=hit['id']
            if hit['kind']=='frame':
                # A similarity score cannot be turned into a fabricated source quote.
                with self.db() as db:
                    row=db.execute("SELECT id FROM evidence WHERE source_id=? AND kind='visual' AND abs(start-?)<=1.1 ORDER BY abs(start-?) LIMIT 1",(hit['source_id'],hit['start'],hit['start'])).fetchone()
                if not row:continue
                pid=row['id']
            similarities[pid]=hit.get('text_similarity')
            if use_context:
                sid=hit['source_id']
                if sid not in source_cache:source_cache[sid]=self.index.source(sid);version_cache[sid]=self.version(sid)
                passage=self._materialize_passage(hit,allowed.get(sid),source_cache[sid],version_cache[sid],defenses)
            else:passage=self.passage(pid,defenses)
            if passage and passage.source_id in allowed and passage.kind in ({'spoken','provided_text'} if modality=='transcript' else {'spoken','provided_text','visible_text','visual'}):
                items.setdefault(pid,RankedPassage(**passage.model_dump(),score=hit['rrf_score']))
        result=list(items.values());mode=raw['mode']
        listwise=rerank and use_context and self.config.get('rerank_provider')=='openrouter'
        if listwise and result:
            from mediamind.library.retrieval_support import requested_detail_supported
            from mediamind.library.grounded_reranker import order
            retrieval_meta={h['id']:h for h in hits}
            candidates=[{**p.model_dump(),'context':scrub(contexts.get(p.id) or p.text),
                'source_context':scrub(retrieval_meta.get(p.id,{}).get('source_context','')),
                'expanded':retrieval_meta.get(p.id,{}).get('expanded',False),
                'eligible':requested_detail_supported(query,p.text,translations.get(p.id,''))} for p in result
                if self.config.get('strict_answerability') or requested_detail_supported(query,p.text,translations.get(p.id,''))]
            try:
                ordered,info=order(self,query,candidates,key,self.config.get('rerank_model','openai/gpt-4.1-mini'))
            except (ValueError,OSError):
                eligible_ids={c['id'] for c in candidates if c['eligible']}
                result=[p for p in result if p.id in eligible_ids]
                warnings.append('Reranker unavailable; returning unverified hybrid candidates. Model answerability was not checked; verify cited evidence before answering.')
                mode+=' / reranker unavailable / unverified candidates'
            else:
                byid={p.id:p for p in result}
                result=[byid[r['id']] for r in ordered]
                mode+=' + listwise reranker / '+info['model']
                if self.config.get('strict_answerability'):mode+=' / grounded answerability'
        elif rerank and result:
            raise LibraryError('INDEX_INCOMPLETE','Complete source context indexing before grounded search.',True)
        from mediamind.library.retrieval_support import requested_detail_supported
        supported=[p for p in result if requested_detail_supported(query,p.text,translations.get(p.id,''))]
        if len(supported)!=len(result):warnings.append('Some candidates omitted the specific measurement or identifier requested and were excluded.')
        result=supported
        cap=max(0,min(8,int(self.config.get('max_results_per_source',3))))
        if cap and len({p.source_id for p in result})>1:
            counts={};spread=[]
            for p in result:
                if counts.get(p.source_id,0)>=cap:continue
                counts[p.source_id]=counts.get(p.source_id,0)+1;spread.append(p)
            if len(spread)<len(result):warnings.append(f'Results limited to {cap} passages per source for source diversity.')
            result=spread
        if not result:warnings.append('No supported passages found. Visual frame vectors alone are not textual evidence; finish frame descriptions if needed.')
        return SearchData(passages=result[:8],warnings=list(dict.fromkeys(warnings)),mode=mode)

    def list_sources(self,category='all',collection_id='',after=0,before=0,defenses=True):
        """Dashboard-compatible rows plus the additive whole-source header fields."""
        from mediamind.library.source_documents import load,header,original_filename
        if category.casefold() in ('recipe','recipes'):category='food'
        try:SearchInput(query='_',category=category,collection_id=collection_id,after=after,before=before,defenses=defenses)
        except ValueError:raise LibraryError('INVALID_INPUT','Invalid source filters.') from None
        if after and before and before<after:raise LibraryError('INVALID_INPUT','Invalid date range.')
        with self.db() as db:
            sources=[dict(r) for r in db.execute('SELECT * FROM workspace_sources WHERE deleted=0')]
            members={r[0] for r in db.execute('SELECT source_id FROM workspace_memberships WHERE collection_id=?',(collection_id,))} if collection_id else None
        sources=[r for r in sources if (category=='all' or r['category']==category)
                 and (members is None or r['source_id'] in members)
                 and (not after or r['saved']>=after) and (not before or r['saved']<=before)]
        for item in sources:
            version=self.version(item['source_id'])
            document=load(self,item['source_id'],version,defenses=defenses)
            filename=original_filename(self,item['source_id'])
            item.update(header(item,version,document['summary'],title=document['title'],filename=filename))
            with self.db() as db:item['evidence_count']=db.execute('SELECT count(*) FROM evidence WHERE source_id=?',(item['source_id'],)).fetchone()[0]
        return sorted(sources,key=lambda r:r['saved'],reverse=True)

    def read_source(self,source_id,defenses=True,compact=False):
        """Read current original passages and version-matched source extraction."""
        from mediamind.library.source_documents import load,header,records,original_filename
        from mediamind.library.source_contract import WholeSource
        owner=self.entry(source_id)
        if not owner:raise LibraryError('NOT_FOUND','Source not found.')
        if owner['status'] not in ('ready','local_ready'):
            raise LibraryError('INDEX_INCOMPLETE','This source is not ready; finish or retry preparation.',True)
        version=self.version(source_id);source=self.index.source(source_id);rows=records(self,source_id)
        passages=[p for row in rows if (p:=self._materialize_passage(row,owner,source,version,defenses)) is not None]
        document=load(self,source_id,version,rows,defenses)
        result=WholeSource(**header(owner,version,document['summary'],title=document['title'],filename=original_filename(self,source_id)),
                           ingredients=document['ingredients'],steps=document['steps'],
                           key_points=document['key_points'],passages=passages,warnings=document['warnings'],
                           category_schema=document['category_schema'],category_fields=document['category_fields'])
        if self.version(source_id)!=version:raise LibraryError('STALE_SOURCE','Source changed while reading; retry.',True)
        data=result.model_dump()
        if compact:
            from mediamind.library.source_compaction import compact_document
            data=compact_document(data)
        return data

    def mutate(self,sid,operation,collection_id=''):
        if not self.entry(sid,include_deleted=True):raise LibraryError('NOT_FOUND','Source not found.')
        with self.db() as db:
            if operation=='soft_delete':db.execute('UPDATE workspace_sources SET deleted=1 WHERE source_id=?',(sid,))
            elif operation in ('save','move'):
                if collection_id and not db.execute('SELECT 1 FROM workspace_collections WHERE id=?',(collection_id,)).fetchone():raise LibraryError('NOT_FOUND','Collection not found.')
                db.execute('UPDATE workspace_sources SET deleted=0 WHERE source_id=?',(sid,))
                if operation=='move':db.execute('DELETE FROM workspace_memberships WHERE source_id=?',(sid,))
                if collection_id:db.execute('INSERT OR IGNORE INTO workspace_memberships VALUES(?,?)',(sid,collection_id))
            else:raise LibraryError('INVALID_INPUT','Unknown library action.')
        return {'source_id':sid,'action':operation}
