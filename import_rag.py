"""Install a supplied RAG database without uploading media or calling a model."""
import argparse
from pathlib import Path
import sqlite3


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database',type=Path)
    p.add_argument('--replace',action='store_true',help='Replace an existing app database; stop the app first.')
    args=p.parse_args();source=args.database.resolve()
    if source.is_dir():source=source/'rag.sqlite3'
    if not source.is_file():p.error('RAG database not found.')
    target=Path(__file__).resolve().parent/'data/citation-index/evidence.sqlite3'
    if source==target.resolve():p.error('Source and target are the same file.')
    if target.exists() and not args.replace:p.error('App database already exists. Stop the app; use --replace only if you intend to replace it.')
    if target.with_name(target.name+'-wal').exists() or target.with_name(target.name+'-shm').exists():
        p.error('Database journal files exist; stop the app and all MCP processes before replacing the database.')
    target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_suffix('.importing')
    try:
        with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True) as src:
            tables={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {'sources','evidence','text_vectors','source_documents'}<=tables:p.error('This is not the expected RAG snapshot.')
            if src.execute('PRAGMA integrity_check').fetchone()[0]!='ok':p.error('RAG integrity check failed.')
            with sqlite3.connect(temporary) as dst:src.backup(dst)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print('RAG installed at '+str(target)+'. No model calls or re-embedding performed.')


if __name__=='__main__':main()
