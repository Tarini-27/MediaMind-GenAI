"""Ranking and answerability regressions; no external model calls."""
import unittest
from unittest.mock import patch
from mediamind.library.citation_search import content_tokens
from mediamind.library.retrieval_support import requested_detail_supported
from mediamind.library.library_service import Library
from tests_team import test_workspace as fixture

class SupportTests(unittest.TestCase):
    def test_stopwords_do_not_supply_keyword_evidence_and_negation_survives(self):
        self.assertEqual(content_tokens('What is the Wi-Fi password?'),['wi','fi','password'])
        self.assertIn('no',content_tokens('No baking is required.'))
    def test_requested_measurement_must_be_in_same_passage_as_ingredient(self):
        self.assertFalse(requested_detail_supported('How many grams of tofu are needed?','Mix tofu with water.'))
        self.assertFalse(requested_detail_supported('How many grams of tofu are needed?','This dish has 30 grams of protein.'))
        self.assertTrue(requested_detail_supported('How many grams of tofu are needed?','Use 200 g tofu.'))
        self.assertTrue(requested_detail_supported('What makes this creamy?','Blend tofu with hot water.'))
    def test_product_identifier_questions_require_more_than_topic_mention(self):
        self.assertFalse(requested_detail_supported('Which brand and model of camera is used?','A man holds a camera.'))
        self.assertTrue(requested_detail_supported('Which brand and model of camera is used?','The camera model is ZV10.'))
    def test_requested_prices_and_names_require_explicit_details(self):
        self.assertFalse(requested_detail_supported("What is the camera's price?",'A camera sits on the table.'))
        self.assertTrue(requested_detail_supported("What is the camera's price?",'The camera costs 400 dollars.'))
        self.assertFalse(requested_detail_supported("What is the teacher's full name?",'A teacher writes on the board.'))
        self.assertTrue(requested_detail_supported("What is the teacher's full name?",'The teacher is named Alex Park.'))
    def test_nutrition_numbers_are_not_product_identifiers(self):
        self.assertFalse(requested_detail_supported('What brand and model of air fryer is recommended?','On-screen text says 55g Protein.'))

    def test_other_language_questions_are_not_subject_to_english_measurement_pattern(self):
        self.assertTrue(requested_detail_supported('किती पनीर वापरले?','थोडे पनीर घाला.'))

class RerankerFilteringTests(unittest.TestCase):
    setUp=fixture.WorkspaceTests.setUp
    tearDown=fixture.WorkspaceTests.tearDown
    upload=fixture.WorkspaceTests.upload
    indexed=fixture.WorkspaceTests.indexed
    # Reuse only the temporary SQLite/media setup.
    def test_rejected_reranker_candidates_are_removed_instead_of_sent_to_end(self):
        sid,pid=self.indexed()
        hit={'id':pid,'kind':'ocr','source_id':sid,'start':0,'rrf_score':.02}
        from mediamind.library.library_service import LibraryError
        with patch.object(self.lib.index,'search',return_value={'matches':[hit],'warnings':[],'mode':'hybrid'}):
            with self.assertRaisesRegex(LibraryError,'Complete source context indexing'):
                self.lib.search_passages('What is added?',rerank=True)
