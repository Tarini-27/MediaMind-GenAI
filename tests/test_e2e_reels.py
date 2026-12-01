"""End-to-end reels runner, offline: fake Gemini extraction and embeddings, real job pipeline and C0 answering."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from evaluation import e2e_reels


def fake_extract(r,key):
    topic=Path(r['filename']).parts[0]
    note=app.validate_recipe({'title':f'{topic} reel','summary':f'A saved {topic} video','category':'other','ingredients':[],'steps':[],
        'key_points':[],'tags':[],'unknowns':[],'entities':[],
        'evidence':[{'id':'E1','quote':f'The {topic} reel says hello','kind':'spoken','timestamp':'00:02'}]})
    return note,{'usage':{'totalTokenCount':1000},'extraction_seconds':0.1}


class E2EReelsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name)
        self.source=root/'Videos';self.run=root/'run'
        for rel,data in {'recipe/a.mp4':b'recipe-bytes','workout/b.mp4':b'workout-bytes','duplicates/dup_a.mp4':b'recipe-bytes',
                         'place/big.mp4':b'x'*2000,'duplicates/README.txt':b'notes'}.items():
            (self.source/rel).parent.mkdir(parents=True,exist_ok=True);(self.source/rel).write_bytes(data)
        self.original=(app.DATA,app.DB)
        self.patches=[patch.dict(os.environ,{'GEMINI_API_KEY':'gemini-test','OPENROUTER_API_KEY':'openrouter-test'},clear=True),
                      patch('dotenv.load_dotenv'),patch.object(app,'extract_live',fake_extract),
                      patch.object(app,'embed',lambda text,key,query=False:[0.1]*768),patch.object(app,'MAX_MEDIA',1000)]
        for p in self.patches:p.start()
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        app.DATA,app.DB=self.original;self.temp.cleanup()
    def run_main(self,*extra):
        with patch('builtins.print'):
            e2e_reels.main(['--source',str(self.source),'--run-dir',str(self.run),'--workflows','fixed',*extra])
        return [json.loads(x) for x in (self.run/'ingest.jsonl').read_text().splitlines()],json.loads((self.run/'summary.json').read_text())

    def test_ingests_through_the_pipeline_detects_duplicates_and_skips_oversized_without_compress(self):
        report,summary=self.run_main()
        by_file={r['file']:r for r in report}
        self.assertEqual(set(by_file),{'recipe/a.mp4','workout/b.mp4','duplicates/dup_a.mp4','place/big.mp4'})
        self.assertEqual((by_file['recipe/a.mp4']['status'],by_file['recipe/a.mp4']['note']['evidence_by_kind']),('approved',{'spoken':1}))
        self.assertTrue(by_file['duplicates/dup_a.mp4']['duplicate'])
        self.assertEqual(by_file['place/big.mp4']['status'],'failed');self.assertIn('--compress',by_file['place/big.mp4']['error'])
        self.assertEqual((summary['ingest'],summary['duplicates_detected'],summary['extraction_tokens']),({'approved':2,'failed':1,'skipped':0},1,2000))
        self.assertEqual((app.DATA,app.DB),self.original)
        self.assertNotIn('gemini-test',(self.run/'ingest.jsonl').read_text()+(self.run/'results.jsonl').read_text())

    def test_oversized_video_is_compressed_copy_and_answers_cite_reel_files(self):
        def compress(path,target):
            target.mkdir(parents=True,exist_ok=True);out=target/'big-compressed.mp4';out.write_bytes(b'small-place-bytes');return out,30.0
        with patch.object(e2e_reels,'compress',compress):report,summary=self.run_main('--compress')
        big=next(r for r in report if r['file']=='place/big.mp4')
        self.assertEqual((big['status'],big['compressed']),('approved',True))
        self.assertEqual((self.source/'place'/'big.mp4').read_bytes(),b'x'*2000)
        results=[json.loads(x) for x in (self.run/'results.jsonl').read_text().splitlines()]
        self.assertEqual(len(results),len(e2e_reels.SMOKE_QUESTIONS))
        cited={p.split(':')[0] for r in results if r['answer'] for c in r['answer']['claims'] for p in c['cited']}
        self.assertTrue(cited and cited<={'recipe/a.mp4','workout/b.mp4','place/big.mp4'})

    def test_skip_ingest_reuses_existing_run_without_extracting(self):
        self.run_main()
        calls=[]
        with patch.object(app,'extract_live',lambda r,key:calls.append(r) or fake_extract(r,key)),patch('builtins.print'):
            e2e_reels.main(['--source',str(self.source),'--run-dir',str(self.run),'--workflows','fixed','--skip-ingest'])
        self.assertEqual(calls,[])
        self.assertEqual(json.loads((self.run/'summary.json').read_text())['ingest'],'skipped (reused)')
        rounds=sorted((self.run/'asks').iterdir())
        self.assertEqual(len(rounds),2)
        self.assertTrue(all((r/'results.jsonl').exists() and any((r/'traces').iterdir()) for r in rounds))
        self.assertEqual(json.loads((self.run/'summary.json').read_text())['metrics']['C0']['mean_model_calls'],0)

if __name__=='__main__':unittest.main()
