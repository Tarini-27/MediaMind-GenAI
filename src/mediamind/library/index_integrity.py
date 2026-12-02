"""Verify both levels of text embeddings before declaring an index ready."""
from mediamind.library.library_service import LibraryError

def require_text_indexes(library,source_id,models):
    with library.db() as db:
        children=db.execute('SELECT count(*) FROM evidence WHERE source_id=?',(source_id,)).fetchone()[0]
        chunks=db.execute('SELECT count(*) FROM rag_chunks WHERE source_id=?',(source_id,)).fetchone()[0]
        if not children or not chunks:
            raise LibraryError('INDEX_ERROR','Source evidence or context chunks are missing.',True)
        for model in models:
            child_count=db.execute('SELECT count(*) FROM text_vectors WHERE model=? AND evidence_id IN (SELECT id FROM evidence WHERE source_id=?)',(model,source_id)).fetchone()[0]
            chunk_count=db.execute('SELECT count(*) FROM chunk_vectors WHERE model=? AND chunk_id IN (SELECT id FROM rag_chunks WHERE source_id=?)',(model,source_id)).fetchone()[0]
            if child_count!=children:
                raise LibraryError('INDEX_ERROR','Text embedding coverage is incomplete.',True)
            if chunk_count!=chunks:
                raise LibraryError('INDEX_ERROR','Context embedding coverage is incomplete; retry preparation.',True)
    return {'passages':children,'context_chunks':chunks,'models':list(models)}
