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


VALIDATION_VERSION = 'grounded-items-v2'


def grounded_values(schema, values, rows):
    """Keep independently supported items; public fields still share evidence IDs."""
    from mediamind.library.source_documents import contains, supporting_text
    from mediamind.security.policy import INJECTION
    byid = {r['id']:r for r in rows if not INJECTION.search(r['text'])}
    result = {}; warnings = []
    for f in schema['fields']:
        name=f['name'];kind=f['type']
        entry=values.get(name,{}) if isinstance(values,dict) else {}
        value=entry.get('value') if isinstance(entry,dict) else None
        ids=entry.get('evidence_ids',[]) if isinstance(entry,dict) else []
        # Fail closed on malformed, unknown and cross-source references. A list
        # item is never grounded against unrelated evidence elsewhere in a source.
        valid_ids=isinstance(ids,list) and 0<len(ids)<=30 and all(isinstance(pid,str) and pid in byid for pid in ids)
        ids=list(dict.fromkeys(ids)) if valid_ids else []
        def matches(part):
            if type(part) is str:
                if not part.strip() or len(part)>3000 or INJECTION.search(part):return []
            if kind in ('number','integer'):
                pattern=r'(?<![\w.])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+|\.\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.]|,\d)'
                return [pid for pid in ids if any(Decimal(m.group().replace(',',''))==Decimal(str(part))
                    for text in supporting_text(byid[pid]) for m in re.finditer(pattern,text))]
            text=str(part).lower() if type(part) is bool else part
            return [pid for pid in ids if any(contains(t,text) for t in supporting_text(byid[pid]))]
        if kind=='text_list':
            if isinstance(value,list) and 0<len(value)<=100 and ids:
                kept=[];support=[];seen=set();rejected=0
                for part in value:
                    hits=matches(part) if type(part) is str else []
                    if not hits:rejected+=1;continue
                    signature=' '.join(part.casefold().split())
                    if signature not in seen:kept.append(part);seen.add(signature)
                    support.extend(hits)
                if kept:result[name]={'value':kept,'evidence_ids':list(dict.fromkeys(support))}
                if rejected:warnings.append(f'Omitted {rejected} unsupported item(s) from {name}; independently supported items were retained.')
        else:
            valid=((kind=='text' and type(value) is str) or
                   (kind=='number' and type(value) in (int,float) and (type(value) is int or math.isfinite(value))) or
                   (kind=='integer' and type(value) is int) or (kind=='boolean' and type(value) is bool))
            hits=matches(value) if valid and ids else []
            if hits:result[name]={'value':value,'evidence_ids':hits}
        if f['required'] and name not in result:
            warnings.append('Required category field '+name+' is not supported by the source.')
    return result,warnings
