"""Role 2 MCP servers over one shared retrieval implementation and frozen schema."""
import argparse,os,sqlite3
from functools import wraps
from typing import Any,Generic,TypeVar,Literal
from fastmcp import FastMCP
from pydantic import BaseModel,Field,ConfigDict
from .library_service import Library,LibraryError
from .passage_contract import SearchResult,PassageResult,PassageData
from .source_contract import SourcesData,WholeSource,SourceHeader

READ={'readOnlyHint':True,'destructiveHint':False,'openWorldHint':False}
WRITE={'readOnlyHint':False,'destructiveHint':False,'idempotentHint':True,'openWorldHint':False}
DELETE={**WRITE,'destructiveHint':True}

T=TypeVar('T')

class EmptyData(BaseModel):
    model_config=ConfigDict(extra='forbid')

class SourceRecord(BaseModel):
    id:str
    filename:str
    sha256:str
    metadata:dict[str,Any]

class SourceData(BaseModel):
    source:SourceRecord
    source_version:str

class FrameData(BaseModel):
    evidence:dict[str,Any]
    mime:Literal['image/png']
    image_base64:str

class VersionData(BaseModel):
    matches:bool
    current_version:str

class ActionData(BaseModel):
    allowed:bool

class MutationData(BaseModel):
    source_id:str
    action:Literal['save','move','soft_delete']

class Result(BaseModel,Generic[T]):
    ok:bool=True
    data:T|EmptyData=Field(default_factory=EmptyData)
    code:str=''
    error:str=''
    retryable:bool=False

def structured_errors(fn):
    """Keep storage failures inside the tool's documented result envelope."""
    @wraps(fn)
    def guarded(*args,**kwargs):
        try:return fn(*args,**kwargs)
        except LibraryError as e:return Result(ok=False,code=e.code,error=str(e),retryable=e.retryable)
        except (sqlite3.OperationalError,TimeoutError,OSError):
            return Result(ok=False,code='STORAGE_UNAVAILABLE',error='Local media storage is temporarily unavailable.',retryable=True)
        except Exception:
            return Result(ok=False,code='INTERNAL_ERROR',error='Tool failed; inspect the local service before retrying.',retryable=False)
    return guarded

def create_servers(lib=None):
    lib=lib or Library()
    servers={name:FastMCP(name+'-mcp') for name in ('media','knowledge','rules','library')}
    @servers['knowledge'].tool(annotations=READ)
    def search_passages(query:str,category:str='all',collection_id:str='',after:float=0,before:float=0,
                        defenses:bool=True,modality:str='multimodal',rerank:bool=True)->SearchResult:
        """The same typed data contract and implementation as the in-process API."""
        try:return SearchResult(data=lib.search_passages(query,category,collection_id,after,before,defenses,modality,rerank))
        except LibraryError as e:return SearchResult(ok=False,code=e.code,error=str(e),retryable=e.retryable)
        except Exception:return SearchResult(ok=False,code='INTERNAL_ERROR',error='Retrieval failed; inspect the local service before retrying.',retryable=False)
    @servers['knowledge'].tool(annotations=READ)
    def get_passage(passage_id:str)->PassageResult:
        """Read exact current evidence; Role 3 must also enforce its per-run retrieved-ID allowlist."""
        try:
            p=lib.passage(passage_id)
            return PassageResult(data=PassageData(passage=p)) if p else PassageResult(ok=False,code='NOT_FOUND',error='Passage not found.')
        except Exception:return PassageResult(ok=False,code='READ_ERROR',error='Could not read passage.',retryable=True)
    @servers['knowledge'].tool(annotations=READ)
    @structured_errors
    def list_sources(category:str='all',collection_id:str='',after:float=0,before:float=0,
                     defenses:bool=True)->Result[SourcesData]:
        """List whole-source summaries with retrieval-equivalent filters, newest first."""
        rows=lib.list_sources(category,collection_id,after,before,defenses)
        return Result[SourcesData](data=SourcesData(sources=[
            SourceHeader.model_validate({k:r[k] for k in SourceHeader.model_fields}) for r in rows]))
    @servers['knowledge'].tool(annotations=READ)
    @structured_errors
    def read_source(source_id:str,defenses:bool=True,compact:bool=False)->Result[WholeSource]:
        """Read a whole source, grounded items and original time-ordered passages."""
        return Result[WholeSource](data=WholeSource.model_validate(lib.read_source(source_id,defenses,compact=compact)))
    @servers['media'].tool(annotations=READ)
    @structured_errors
    def inspect_source(source_id:str)->Result[SourceData]:
        if not lib.entry(source_id):return Result(ok=False,code='NOT_FOUND',error='Source not found.')
        source=lib.index.source(source_id)
        return Result[SourceData](data={'source':source,'source_version':lib.version(source_id)})
    @servers['media'].tool(annotations=READ)
    def get_frame(frame_id:str)->Result[FrameData]:
        try:
            e=lib.index.evidence(frame_id)
            if not e or not lib.entry(e['source_id']):return Result(ok=False,code='NOT_FOUND',error='Frame not found.')
            return Result[FrameData](data=lib.index.frame_image(frame_id))
        except Exception:return Result(ok=False,code='FRAME_NOT_AVAILABLE',error='Cited frame cannot be reproduced.',retryable=False)
    @servers['rules'].tool(annotations=READ)
    @structured_errors
    def check_source_version(source_id:str,source_version:str)->Result[VersionData]:
        if not lib.entry(source_id):return Result(ok=False,code='NOT_FOUND',error='Source not found.')
        current=lib.version(source_id)
        return Result[VersionData](data={'matches':current==source_version,'current_version':current},
            code='' if current==source_version else 'STALE_SOURCE')
    @servers['rules'].tool(annotations=READ)
    @structured_errors
    def check_action(source_id:str,action:str)->Result[ActionData]:
        if not lib.entry(source_id,True):return Result(ok=False,code='NOT_FOUND',error='Source not found.')
        return Result[ActionData](data={'allowed':action in ('save','move','soft_delete')})
    def mutate(sid,action,collection=''):
        try:return Result[MutationData](data=lib.mutate(sid,action,collection))
        except LibraryError as e:return Result(ok=False,code=e.code,error=str(e),retryable=e.retryable)
    @servers['library'].tool(annotations=WRITE)
    @structured_errors
    def save_source(source_id:str,collection_id:str='')->Result[MutationData]:return mutate(source_id,'save',collection_id)
    @servers['library'].tool(annotations=WRITE)
    @structured_errors
    def move_source(source_id:str,collection_id:str)->Result[MutationData]:return mutate(source_id,'move',collection_id)
    @servers['library'].tool(annotations=DELETE)
    @structured_errors
    def soft_delete_source(source_id:str)->Result[MutationData]:return mutate(source_id,'soft_delete')
    return servers

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('server',choices=['media','knowledge','rules','library']);p.add_argument('--port',type=int)
    a=p.parse_args();create_servers()[a.server].run(transport='http',host='127.0.0.1',port=a.port or {'media':8931,'knowledge':8932,'rules':8933,'library':8934}[a.server])
