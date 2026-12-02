"""Validate frame evidence before any of a model batch is committed."""
import json,re
from pydantic import BaseModel,ConfigDict,ValidationError
from mediamind.library.library_service import LibraryError

class OnScreenText(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    text:str
    language:str
    english_translation:str

class FrameEvidence(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    id:str
    description:str
    ocr:list[OnScreenText]
    uncertainty:str

class FrameBatch(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    frames:list[FrameEvidence]

def parse_frames(response,expected):
    if response.get('status') not in (None,'completed'):
        raise ValueError('incomplete response')
    raw=response.get('output_text')
    if not isinstance(raw,str) or not raw.strip():
        raw=''.join(p.get('text','') for m in response.get('output',[]) if m.get('type')=='message'
            for p in m.get('content',[]) if p.get('type')=='output_text')
    # Some providers still wrap otherwise valid JSON in a Markdown code fence.
    raw=raw.strip();fenced=re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```',raw,re.IGNORECASE)
    if fenced:raw=fenced.group(1)
    batch=FrameBatch.model_validate_json(raw)
    ids=[f.id for f in batch.frames]
    if len(ids)!=len(expected) or set(ids)!=set(expected) or any(not f.description.strip() for f in batch.frames):
        raise ValueError('frame IDs/descriptions do not match inputs')
    return [f.model_dump() for f in batch.frames]

def request_frames(client,content,expected):
    schema=FrameBatch.model_json_schema()
    schema['$defs']['FrameEvidence']['properties']['id']['enum']=sorted(expected)
    for attempt in range(2):
        prompt=content if attempt==0 else content+[{'type':'input_text','text':
            'The previous response could not be validated. Return only the complete JSON object matching the supplied schema. '
            'Include every supplied image ID exactly once. No Markdown or extra prose.'}]
        response=client.request('responses',{'model':client.config.extraction_model,
            'input':[{'role':'user','content':prompt}],'max_output_tokens':8000,
            'text':{'format':{'type':'json_schema','name':'frame_evidence','strict':True,'schema':schema}}})
        try:return parse_frames(response,expected)
        except (ValueError,TypeError,KeyError,AttributeError):
            if attempt==1:raise LibraryError('EXTRACTION_SCHEMA_ERROR',
                'Frame descriptions could not be validated after two attempts. Completed batches are retained; retry to resume.',True) from None
