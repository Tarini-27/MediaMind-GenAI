"""Grounding, multilingual context and local query planning regressions."""
import json,unittest
from unittest.mock import patch
from tests_team import test_workspace as fixture
from mediamind.library.grounded_reranker import order
from mediamind.library.retrieval_support import requested_detail_supported
from mediamind.library.retrieval_context import build
from mediamind.library.query_plan import variants

class GroundedTests(unittest.TestCase):
    setUp=fixture.WorkspaceTests.setUp
    tearDown=fixture.WorkspaceTests.tearDown
    upload=fixture.WorkspaceTests.upload
    indexed=fixture.WorkspaceTests.indexed
    def test_exact_fields_do_not_accept_related_context(self):
        for q,t in [
            ('What room number did they stay in?','Hotel price ₹17,000'),
            ('What is the Wi-Fi password?','Wi-Fi is provided.'),
            ('What exact kilogram weight is printed?','Three dumbbells on a mat.'),
            ('What gram dose of creatine is prescribed?','8 benefits of creatine.'),
            ('What is the flight booking confirmation number?','Enquiry/Booking 7510353335'),
            ('What time of day does Monday start?','MONDAY: glutes and quads'),
            ('What is the DOI?','Harness Engineering research paper')]:
            self.assertFalse(requested_detail_supported(q,t),(q,t))
        self.assertTrue(requested_detail_supported('What room number?','Room number: 315'))
        self.assertTrue(requested_detail_supported('What time does it start?','Starts at 6:30 PM'))
        self.assertTrue(requested_detail_supported('What is the DOI?','doi: 10.1234/hello'))
    def test_translation_preserved_and_same_text_in_two_modalities_supported(self):
        sid,pid=self.indexed()
        with self.lib.db() as d:
            d.execute('UPDATE evidence SET details=? WHERE id=?',(json.dumps({'english_translation':'Add broccoli to pasta.'}),pid))
            d.execute('INSERT INTO evidence VALUES(?,?,?,?,?,?,?,?)',(sid+':s0',sid,'speech',0,1,'पास्तामध्ये ब्रोकली घाला.','fixture','{}'))
        before=self.lib.version(sid);self.assertEqual(build(self.lib),2)
        with self.lib.db() as d:rows=d.execute('SELECT text FROM retrieval_contexts').fetchall()
        self.assertTrue(any('Add broccoli to pasta.' in r[0] for r in rows));self.assertEqual(before,self.lib.version(sid))
    def test_local_query_plan_makes_no_model_calls(self):
        self.lib.config['query_planner_model']='local'
        with patch('mediamind.provider.OpenRouter.request') as request:
            qs=variants(self.lib,'Which recipe uses paneer without cream and what is its protein content?','TEST')
        request.assert_not_called();self.assertIn('without',qs[1]);self.assertLessEqual(len(qs),3)
    def test_quote_must_come_from_own_passage_and_cannot_be_borrowed_from_context(self):
        sid,pid=self.indexed();candidate=self.lib.passage(pid).model_dump();candidate['context']='The hotel room number is 315.'
        response={'status':'completed','output_text':json.dumps({'answerable':True,'ranked':[{'candidate':'P1','relevance':3,'supporting_quote':'room number is 315'}]})}
        with patch('mediamind.library.grounded_reranker.OpenRouter.request',return_value=response):
            rows,_=order(self.lib,'What is the room number?',[candidate],'TEST','openai/gpt-4.1-mini')
        self.assertEqual(rows,[])
    def test_grounded_decision_caches_and_keeps_original_script(self):
        sid,pid=self.indexed();candidate=self.lib.passage(pid).model_dump()
        response={'status':'completed','output_text':json.dumps({'answerable':True,'ranked':[{'candidate':'P1','relevance':3,'supporting_quote':'ब्रोकली'}]},ensure_ascii=False)}
        with patch('mediamind.library.grounded_reranker.OpenRouter.request',return_value=response) as request:
            rows,_=order(self.lib,'What should I add?',[candidate],'TEST','openai/gpt-4.1-mini')
            again,_=order(self.lib,'What should I add?',[candidate],'TEST','openai/gpt-4.1-mini')
        self.assertEqual(rows,[{'id':pid,'relevance':3}]);self.assertEqual(again,rows);self.assertEqual(request.call_count,1)
    def test_english_field_checks_accept_own_translation_without_changing_original(self):
        self.assertTrue(requested_detail_supported('What is the room number?','खोली क्रमांक ३१५','Room number 315'))
        self.assertTrue(requested_detail_supported('What is the room number?','खोली क्रमांक ३१५'))
        self.assertFalse(requested_detail_supported('What is the room number?','हॉटेलची किंमत १७०००','Hotel price 17000'))
    def test_malformed_model_decision_has_one_bounded_repair_attempt(self):
        sid,pid=self.indexed();candidate=self.lib.passage(pid).model_dump()
        wrong={'status':'completed','output_text':json.dumps({'answerable':True,'ranked':[{'candidate':'UNKNOWN','relevance':3,'supporting_quote':'ब्रोकली'}]})}
        correct={'status':'completed','output_text':json.dumps({'answerable':True,'ranked':[{'candidate':'P1','relevance':3,'supporting_quote':'ब्रोकली'}]})}
        with patch('mediamind.library.grounded_reranker.OpenRouter.request',side_effect=[wrong,correct]) as request:
            rows,_=order(self.lib,'What is added?',[candidate],'TEST','openai/gpt-4.1-mini')
        self.assertEqual(request.call_count,2);self.assertEqual(rows[0]['id'],pid)
    def test_batch_materialization_keeps_public_citation_contract(self):
        sid,pid=self.indexed();before=self.lib.passage(pid)
        from mediamind.library.context_chunks import build as parent_build
        parent_build(self.lib)
        hit={'id':pid,'score':.02,'semantic_similarity':.9,'context':'A broccoli recipe.'}
        with patch('mediamind.library.retrieval_candidates.rank',return_value=[hit]):
            result=self.lib.search_passages('What is added?',rerank=False)
        after=result.passages[0].model_dump();after.pop('score')
        self.assertEqual(after,before.model_dump())
    def test_context_readiness_rejects_missing_and_stale_derived_vectors(self):
        import numpy as np
        from mediamind.library.retrieval_context import require_ready
        from mediamind.library.library_service import LibraryError
        from mediamind.library.context_chunks import CLOUD
        sid,pid=self.indexed();build(self.lib)
        with self.assertRaises(LibraryError):require_ready(self.lib,sid)
        with self.lib.db() as d:
            digest=d.execute('SELECT input_hash FROM retrieval_contexts WHERE evidence_id=?',(pid,)).fetchone()[0]
            d.execute('INSERT INTO retrieval_context_vectors VALUES(?,?,?,?)',(digest,CLOUD,2,np.ones(2,dtype='<f4').tobytes()))
        self.assertEqual(require_ready(self.lib,sid),1)
        with self.lib.db() as d:d.execute('UPDATE evidence SET text=? WHERE id=?',('Changed source extraction',pid))
        with self.assertRaises(LibraryError):require_ready(self.lib,sid)
