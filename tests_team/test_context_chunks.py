"""Parent/child provenance, stale indexes and model-space isolation."""
import hashlib,json,unittest
from unittest.mock import patch
import numpy as np
from tests_team import test_workspace as fixture
from mediamind.library.context_chunks import build,rank,tables,TEXT_MODEL,CLOUD,cache_queries

class ContextTests(unittest.TestCase):
    setUp=fixture.WorkspaceTests.setUp
    tearDown=fixture.WorkspaceTests.tearDown
    upload=fixture.WorkspaceTests.upload
    indexed=fixture.WorkspaceTests.indexed
    def test_chunk_ids_are_stable_original_ids_and_versions_unchanged(self):
        sid,pid=self.indexed();before=self.lib.version(sid);tables(self.lib)
        with self.lib.db() as d:
            d.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?)',(sid+':s1',sid,'speech',1,2,'Blend the paneer.','test','{}'))
            d.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?)',(sid+':s2',sid,'speech',3,4,'Add hot water.','test','{}'))
        before=self.lib.version(sid);build(self.lib)
        with self.lib.db() as d:one=[dict(r) for r in d.execute('SELECT * FROM rag_chunks ORDER BY id')]
        build(self.lib)
        with self.lib.db() as d:two=[dict(r) for r in d.execute('SELECT * FROM rag_chunks ORDER BY id')]
        self.assertEqual(one,two);self.assertEqual(before,self.lib.version(sid))
        speech=[c for c in one if c['kind']=='speech'][0]
        self.assertEqual(speech['text'],'Blend the paneer. Add hot water.')
        self.assertEqual(json.loads(speech['members']),[sid+':s1',sid+':s2'])
        self.assertEqual(speech['start'],1);self.assertEqual(speech['end'],4)
        self.assertEqual(self.lib.passage(pid).text,'पास्तामध्ये ब्रोकली घाला.')
    def test_source_deletion_and_stale_context_do_not_leak_into_ranking(self):
        sid,pid=self.indexed();build(self.lib)
        with self.lib.db() as d:
            d.execute('UPDATE evidence SET text=? WHERE id=?',('Updated evidence',pid))
        # A lexical search is sufficient to check that old parent text cannot
        # supply a match after extraction changed.
        hits=rank(self.lib,'ब्रोकली',{sid},{'ocr'},mode='bm25')
        self.assertEqual(hits,[])
        self.lib.mutate(sid,'soft_delete')
        self.assertEqual(rank(self.lib,'Updated',set(self.lib.allowed()),{'ocr'},mode='bm25'),[])
    def test_same_query_different_models_keep_vectors_separate(self):
        tables(self.lib);q='Which ingredient is added?';digest=hashlib.sha256(q.encode()).hexdigest()
        with self.lib.db() as d:
            d.execute('INSERT INTO retrieval_query_vectors VALUES(?,?,?,?)',(digest,TEXT_MODEL,2,np.array([1,0],dtype='<f4').tobytes()))
        with patch('mediamind.library.context_chunks.OpenRouter.embed',return_value=[[0.,1.]]) as embed:
            cache_queries(self.lib,[q],CLOUD,'TEST_KEY')
        self.assertEqual(embed.call_count,1)
        with self.lib.db() as d:self.assertEqual(d.execute('SELECT count(*) FROM retrieval_query_vectors').fetchone()[0],2)
    def test_parent_search_still_returns_original_citation_ids(self):
        sid,pid=self.indexed();build(self.lib)
        hits=rank(self.lib,'ब्रोकली',{sid},{'ocr'},mode='bm25')
        self.assertEqual(hits[0]['id'],pid)
        self.assertNotIn(':chunk:',hits[0]['id'])
