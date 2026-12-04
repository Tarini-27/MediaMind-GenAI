"""Role 3's only entry point into Role 2's library: same service and data as knowledge MCP, no agent logic."""
from mediamind.library.library_service import Library, LibraryError
from mediamind.library.passage_contract import Passage
from mediamind.library.source_contract import SourceHeader

def categories():return Library().categories()

def category_schemas():
    lib=Library()
    return {name:lib.category_schema(name) for name in lib.categories()}

def allowed(category='all',collection_id='',after=0,before=0):
    """IDs of sources that finished preparation and match the filters."""
    return Library().allowed(category,collection_id,after,before)

def retrieve(query,category='all',collection_id='',after=0,before=0,defenses=True,modality='multimodal',rerank=True):
    return Library().search_passages(query,category,collection_id,after,before,defenses,modality,rerank).model_dump()

def get_passage(passage_id):
    result=Library().passage(passage_id)
    return result.model_dump() if result else None

def citation_payload(passage):
    """Project to frozen source fields. Ranking scores never enter approval payloads."""
    return Passage.model_validate({k:passage[k] for k in Passage.model_fields}).model_dump()

def source_version(source_id):
    lib=Library()
    return lib.version(source_id) if lib.entry(source_id) else None

def inspect_source(source_id):
    """Stored file record and current version, or None for a missing or removed source."""
    lib=Library()
    if not lib.entry(source_id):return None
    return {'source':lib.index.source(source_id),'source_version':lib.version(source_id)}

def frame(frame_id):
    """The PNG behind a cited frame, re-read from the hash-checked original; None if the frame or its source is gone."""
    lib=Library();evidence=lib.index.evidence(frame_id)
    if not evidence or not lib.entry(evidence['source_id']):return None
    try:return lib.index.frame_image(frame_id)
    except LibraryError:raise
    except ValueError:raise LibraryError('FRAME_NOT_AVAILABLE','Cited frame cannot be reproduced.') from None

def list_sources(category='all',collection_id='',after=0,before=0,defenses=True):
    """All matching non-deleted source headers, newest first; no model calls."""
    rows=Library().list_sources(category,collection_id,after,before,defenses)
    return {'sources':[SourceHeader.model_validate({k:r[k] for k in SourceHeader.model_fields}).model_dump() for r in rows]}

def read_source(source_id,defenses=True,compact=False):
    """Whole-source extraction plus original citation-ready passages."""
    return Library().read_source(source_id,defenses,compact=compact)
