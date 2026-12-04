"""Regression: child vectors alone must not qualify a source as fully indexed."""
import unittest
import numpy as np
from tests_team import test_workspace as fixture
from mediamind.library.context_chunks import build,TEXT_MODEL,CLOUD
from mediamind.library.index_integrity import require_text_indexes
from mediamind.library.library_service import LibraryError

class IntegrityTests(unittest.TestCase):
    setUp=fixture.WorkspaceTests.setUp
    tearDown=fixture.WorkspaceTests.tearDown
    upload=fixture.WorkspaceTests.upload
    indexed=fixture.WorkspaceTests.indexed
    def test_missing_context_vectors_rejected_then_completed_vectors_accepted(self):
        sid,pid=self.indexed();build(self.lib)
        with self.lib.db() as db:
            for model in (TEXT_MODEL,CLOUD):db.execute('INSERT INTO text_vectors VALUES(?,?,?,?)',(pid,model,2,np.ones(2,dtype='<f4').tobytes()))
        with self.assertRaisesRegex(LibraryError,'Context embedding coverage'):
            require_text_indexes(self.lib,sid,(TEXT_MODEL,CLOUD))
        with self.lib.db() as db:
            chunks=db.execute('SELECT id FROM rag_chunks WHERE source_id=?',(sid,)).fetchall()
            for model in (TEXT_MODEL,CLOUD):
                for r in chunks:db.execute('INSERT INTO chunk_vectors VALUES(?,?,?,?)',(r['id'],model,2,np.ones(2,dtype='<f4').tobytes()))
        self.assertEqual(require_text_indexes(self.lib,sid,(TEXT_MODEL,CLOUD))['passages'],1)
