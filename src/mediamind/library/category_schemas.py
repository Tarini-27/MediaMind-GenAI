"""Bounded user-defined category fields; values always retain source evidence."""
import hashlib, json, math, re
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, create_model

class FieldDefinition(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    name: str = Field(pattern=r'^[a-z][a-z0-9_]{0,39}$')
    type: Literal['text', 'number', 'integer', 'boolean', 'text_list'] = 'text'
    description: str = Field(default='', max_length=240)
    required: bool = False

class CategorySchema(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    fields: list[FieldDefinition] = Field(min_length=1, max_length=20)


def normalize(value):
    schema = CategorySchema.model_validate(value).model_dump()
    names = [f['name'] for f in schema['fields']]
    if len(names) != len(set(names)) or any(n.startswith('model_') for n in names):
        raise ValueError('Field names must be unique and cannot start with model_.')
    return schema


def fields(*names):
    return normalize({'fields':[{'name':name, 'type':'text_list' if name.endswith('_list') else 'text'} for name in names]})

BUILTINS = {
    'food': fields('dish_name', 'ingredients_list', 'preparation_list', 'equipment_list', 'cooking_time'),
    'travel': fields('destination', 'places_list', 'activities_list', 'transport', 'cost', 'best_time'),
    'fitness': fields('workout_name', 'exercises_list', 'sets', 'repetitions', 'duration', 'equipment_list'),
    'learning': fields('topic', 'concepts_list', 'definitions_list', 'examples_list', 'resources_list'),
    'lifestyle': fields('subject', 'products_list', 'tips_list', 'routine_list', 'cost'),
    'other': fields('subject', 'facts_list', 'actions_list', 'entities_list'),
}
DEFAULT = BUILTINS['other']


def fingerprint(schema):
    return hashlib.sha256(json.dumps(schema,sort_keys=True).encode()).hexdigest()


def extraction_model(base, schema):
    types = {'text':str,'number':float,'integer':int,'boolean':bool,'text_list':list[str]}
    definitions = {}
    for f in schema['fields']:
        item = create_model('Value_'+f['name'], __doc__=f['description'] or None, __config__=ConfigDict(extra='forbid', strict=True, allow_inf_nan=False),
            value=(types[f['type']] | None, Field(description=(
                'Every string or text-list item must be a short contiguous EXACT QUOTE copied from one cited evidence text or its supplied English translation. Do not paraphrase, invent a label, combine excerpts or define unstated terms. Null means not explicitly supported.'
                if f['type'] in ('text','text_list') else
                'An explicit source value of the declared type; null when not stated.'))),
            evidence_ids=(list[str], Field(max_length=30)))
        definitions[f['name']] = (item, ...)
    values = create_model('CategoryFields', __config__=ConfigDict(extra='forbid'), **definitions)
    return create_model('CategoryExtraction', __base__=base, category_fields=(values, ...))


def grounded_values(schema, values, rows):
    """Reject unknown fields/types and any value absent from its cited source text."""
    from mediamind.library.source_documents import contains, supporting_text
    from mediamind.security.policy import INJECTION
    byid = {r['id']:r for r in rows if not INJECTION.search(r['text'])}
    result = {}; warnings = []
    for f in schema['fields']:
        item = values.get(f['name'], {}) if isinstance(values,dict) else {}
        value = item.get('value') if isinstance(item,dict) else None
        ids = item.get('evidence_ids',[]) if isinstance(item,dict) else []
        kind = f['type']
        valid = ((kind=='text' and type(value) is str and 0<len(value)<=3000) or
                 (kind=='number' and type(value) in (int,float) and math.isfinite(value)) or
                 (kind=='integer' and type(value) is int) or
                 (kind=='boolean' and type(value) is bool) or
                 (kind=='text_list' and type(value) is list and 0<len(value)<=100 and
                  all(type(v) is str and 0<len(v)<=3000 for v in value)))
        valid = valid and isinstance(ids,list) and 0<len(ids)<=30 and all(isinstance(i,str) and i in byid for i in ids)
        if valid:
            parts = value if kind=='text_list' else [value]
            for part in parts:
                text = str(part).lower() if type(part) is bool else str(part)
                texts=[t for pid in ids for t in supporting_text(byid[pid])]
                if kind in ('number','integer'):
                    # Compare complete numeric tokens: 2.0 may quote 2, but 2
                    # must not be accepted from 2.5, 20 or 2,000.
                    pattern=r'(?<![\w.])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+|\.\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.]|,\d)'
                    supported=any(Decimal(m.group().replace(',',''))==Decimal(str(part))
                                  for source in texts for m in re.finditer(pattern,source))
                else:supported=any(contains(t,text) for t in texts)
                if INJECTION.search(text) or not supported:
                    valid = False; break
        if valid:
            result[f['name']] = {'value':value,'evidence_ids':list(dict.fromkeys(ids))}
        elif f['required']:
            warnings.append('Required category field '+f['name']+' is not supported by the source.')
    return result, warnings
