"""Role 3 Python entry point: same service and data as knowledge MCP, no agent logic."""
from .library_service import Library
from .passage_contract import Passage
from .source_contract import SourceHeader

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

def list_sources(category='all',collection_id='',after=0,before=0,defenses=True):
    """All matching non-deleted source headers, newest first; no model calls."""
    rows=Library().list_sources(category,collection_id,after,before,defenses)
    return {'sources':[SourceHeader.model_validate({k:r[k] for k in SourceHeader.model_fields}).model_dump() for r in rows]}

def read_source(source_id,defenses=True,compact=False):
    """Whole-source extraction plus original citation-ready passages."""
    return Library().read_source(source_id,defenses,compact=compact)
