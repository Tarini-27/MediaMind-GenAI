"""Conservative optional read compaction; original evidence and IDs never change."""
from mediamind.provider import unicode_tokens

# Keep content words, order, numbers, spatial relations and negation. This only
# removes harmless caption boilerplate; no similarity model guesses equivalence.
BOILERPLATE={'a','an','the','is','are','was','were','there','image','frame',
             'shows','showing','depicts','depicting','visible'}


def visual_signature(text):
    return tuple(t for t in unicode_tokens(text) if t not in BOILERPLATE)


def compact_passages(passages,protected_ids=(),max_gap=3.):
    """Collapse adjacent equivalent visual captions; retain every linked item ID."""
    protected=set(protected_ids);result=[];last_signature=None;last_time=None
    for passage in passages:
        if passage['kind']!='visual':
            result.append(passage);continue
        signature=visual_signature(passage['text']);seconds=passage.get('seconds')
        adjacent=seconds is not None and last_time is not None and 0<=seconds-last_time<=max_gap
        duplicate=bool(signature) and signature==last_signature and adjacent
        if not duplicate or passage['id'] in protected:result.append(passage)
        last_signature=signature;last_time=seconds
    return result


def compact_document(document):
    protected={pid for field in ('ingredients','steps','key_points')
               for item in document[field] for pid in item['evidence_ids']}
    protected.update(pid for item in document.get('category_fields',{}).values() for pid in item['evidence_ids'])
    return {**document,'passages':compact_passages(document['passages'],protected)}
