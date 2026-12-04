"""Local SQLite state shared by preferences and LangGraph memory."""
import os,sqlite3
from contextlib import contextmanager
from pathlib import Path
from mediamind.provider import unicode_tokens

DATA=Path(os.environ.get('KNOWLEDGE_DATA_DIR',str(Path(__file__).resolve().parents[3]/'data')))
DB=DATA/'memory.sqlite3'

def init():DATA.mkdir(parents=True,exist_ok=True)

@contextmanager
def conn():
    init();db=sqlite3.connect(DB,timeout=20);db.row_factory=sqlite3.Row
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback();raise
    finally:db.close()

def tokens(text):return unicode_tokens(text)
