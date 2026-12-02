"""BM25 with positive Robertson IDF, including one-document libraries."""
from collections import Counter
from math import log1p
from rank_bm25 import BM25Okapi


def bm25(tokens):
    corpus=[row or ['__empty__'] for row in tokens]
    if not corpus:raise ValueError('BM25 requires at least one document.')
    model=BM25Okapi(corpus)
    frequencies=Counter(term for row in corpus for term in set(row))
    size=len(corpus)
    model.idf={term:log1p((size-count+.5)/(count+.5)) for term,count in frequencies.items()}
    return model
