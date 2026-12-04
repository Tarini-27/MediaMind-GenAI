"""Bounded English query reformulation; no source facts or evaluation labels."""
import re
from mediamind.library.citation_search import content_tokens

def variants(lib,query,key):
    # No network or model call on the critical search path. Keep all entity
    # words, measurements and negation; only remove ordinary stop words.
    compact=' '.join(content_tokens(query))
    clauses=re.split(r'\?\s+(?=what|which|how|where|who)|;\s*|\band\s+(?=what|which|how|where|who)',query,flags=re.I)
    parts=[c.strip() for c in clauses if c.strip() and c.strip()!=query]
    return list(dict.fromkeys([query]+(parts if len(parts)>1 else [compact])))[:3]
