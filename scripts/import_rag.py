"""Install a supplied RAG database without uploading media or calling a model."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile


def install(source,target,replace=False):
    source=Path(source).resolve();target=Path(target).resolve()
    if source.is_dir():source=source/'rag.sqlite3'
    if not source.is_file():raise ValueError('RAG database not found.')
    if source==target:raise ValueError('Source and target are the same file.')
    if target.exists() and not replace:raise ValueError('App database already exists. Stop the app; use --replace only if you intend to replace it.')
    if any(target.with_name(target.name+suffix).exists() for suffix in ('-wal','-shm')):
        raise ValueError('Database journal files exist; stop the app and all MCP processes before replacing the database.')
    target.parent.mkdir(parents=True,exist_ok=True)
    handle,name=tempfile.mkstemp(prefix='rag-',suffix='.importing',dir=target.parent)
    os.close(handle);temporary=Path(name)
    try:
        # sqlite3.Connection.__exit__ commits/rolls back but never closes.
        # Both handles must be closed before replace/unlink, especially on Windows.
        with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src:
            tables={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {'sources','evidence','text_vectors','source_documents'}<=tables:
                raise ValueError('This is not the expected RAG snapshot.')
            if src.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('RAG integrity check failed.')
            with closing(sqlite3.connect(temporary)) as dst:src.backup(dst)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('--replace',action='store_true',help='Replace an existing app database; stop the app first.')
    args=parser.parse_args()
    directory=Path(os.environ.get('CITATION_INDEX_DIR',str(Path(__file__).resolve().parents[1]/'data/citation-index')))
    try:target=install(args.database,directory/'evidence.sqlite3',args.replace)
    except ValueError as error:parser.error(str(error))
    print('RAG installed at '+str(target)+'. No model calls or re-embedding performed.')


if __name__=='__main__':main()
