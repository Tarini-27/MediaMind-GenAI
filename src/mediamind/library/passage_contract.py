"""Frozen Role 2 -> Role 3 passage contract, version 1. No internal vectors."""
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field

class Passage(BaseModel):
    model_config=ConfigDict(extra='forbid',frozen=True,allow_inf_nan=False)
    id:str
    source_id:str
    title:str
    text:str
    kind:Literal['spoken','visible_text','visual','provided_text']
    timestamp:str
    seconds:float|None
    timestamp_quality:Literal['approximate_model_report','not_available']
    category:str
    saved_at:str
    source_version:str=Field(pattern='^[a-f0-9]{64}$')
    media_url:str

class RankedPassage(Passage):
    score:float

class SearchData(BaseModel):
    passages:list[RankedPassage]=Field(default_factory=list,max_length=8)
    warnings:list[str]=Field(default_factory=list)
    mode:str='BM25 + vectors / RRF'

class PassageData(BaseModel):
    passage:Passage|None=None

class SearchInput(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    query:str=Field(min_length=1,max_length=2000)
    category:str='all'
    collection_id:str=''
    after:float=Field(default=0,ge=0)
    before:float=Field(default=0,ge=0)
    defenses:bool=True
    modality:Literal['multimodal','transcript']='multimodal'
    rerank:bool=True

class SearchResult(BaseModel):
    ok:bool=True
    data:SearchData=Field(default_factory=SearchData)
    error:str=''
    code:str=''
    retryable:bool=False

class PassageResult(BaseModel):
    ok:bool=True
    data:PassageData=Field(default_factory=PassageData)
    error:str=''
    code:str=''
    retryable:bool=False
