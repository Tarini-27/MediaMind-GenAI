"""Additive whole-source contract. The existing Passage schema stays unchanged."""
from pydantic import BaseModel, ConfigDict, Field
from mediamind.library.passage_contract import Passage


class SourceHeader(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source_id: str
    title: str
    filename: str = ''
    category: str
    saved_at: str
    source_version: str = Field(pattern='^[a-f0-9]{64}$')
    summary: str


class Ingredient(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    name: str = Field(min_length=1, max_length=500)
    quantity: str = Field(max_length=300)
    evidence_ids: list[str] = Field(min_length=1, max_length=30)


class SourcePoint(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    text: str = Field(min_length=1, max_length=3000)
    evidence_ids: list[str] = Field(min_length=1, max_length=30)


class EvidenceSelection(BaseModel):
    """The model selects records; code copies their original text verbatim."""
    model_config = ConfigDict(extra='forbid', strict=True)
    evidence_ids: list[str] = Field(min_length=1, max_length=30)


class Extraction(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    is_recipe: bool
    title: str = Field(min_length=1, max_length=120)
    title_evidence_ids: list[str] = Field(min_length=1, max_length=30)
    summary: str = Field(max_length=2000)
    summary_evidence_ids: list[str] = Field(max_length=100)
    ingredients: list[Ingredient] = Field(max_length=200)
    steps: list[EvidenceSelection] = Field(max_length=200)
    key_points: list[EvidenceSelection] = Field(max_length=100)


class SourcesData(BaseModel):
    sources: list[SourceHeader] = Field(default_factory=list)


class CategoryValue(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)
    value: str | float | int | bool | list[str]
    evidence_ids: list[str]


class WholeSource(SourceHeader):
    category_schema: dict = Field(default_factory=dict)
    category_fields: dict[str, CategoryValue] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    ingredients: list[Ingredient] = Field(default_factory=list)
    steps: list[SourcePoint] = Field(default_factory=list)
    key_points: list[SourcePoint] = Field(default_factory=list)
    passages: list[Passage] = Field(default_factory=list)
