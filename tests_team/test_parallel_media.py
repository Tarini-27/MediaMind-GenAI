"""Atomic admission, three-worker scheduling and global resource limits."""
import concurrent.futures,io,json,threading,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from tests_team import test_workspace as fixture
from mediamind.api import library as web
from mediamind.library.visual_ingestion import prepare_visuals

class ParallelMediaTests(unittest.TestCase):
    setUp=fixture.WorkspaceTests.setUp
    tearDown=fixture.WorkspaceTests.tearDown
    upload=fixture.WorkspaceTests.upload
    indexed=fixture.WorkspaceTests.indexed
    def colour(self,colour):
        b=io.BytesIO();Image.new('RGB',(24,24),colour).save(b,format='PNG');return b.getvalue()
    def test_admission_is_three_unfinished_files_and_releases_when_one_finishes(self):
        ids=[self.upload(content=self.colour(c)) for c in ('red','green','blue')]
        r=self.client.post('/api/uploads',json={'filename':'fourth.png'},headers=self.headers)
        self.assertEqual(r.status_code,400);self.assertEqual(r.json()['code'],'UPLOAD_LIMIT')
        web.update(self.lib,ids[0],'ready')
        self.assertEqual(self.client.post('/api/uploads',json={'filename':'fourth.png'},headers=self.headers).status_code,200)
    def test_three_worker_threads_claim_distinct_files_and_overlap(self):
        ids={self.upload(content=self.colour(c)) for c in ('red','green','blue')}
        started=set();lock=threading.Lock();all_started=threading.Event();release=threading.Event()
        def prepare(lib,sid,key,phase):
            with lock:
                self.assertNotIn(sid,started);started.add(sid)
                if len(started)==3:all_started.set()
            self.assertTrue(release.wait(5))
        web._stop.clear();threads=[]
        try:
            with patch('mediamind.library.import_pipeline.prepare',side_effect=prepare):
                threads=[threading.Thread(target=web.worker,daemon=True) for _ in range(3)]
                for t in threads:t.start()
                self.assertTrue(all_started.wait(5));self.assertEqual(started,ids)
                self.assertEqual({self.lib.entry(s)['status'] for s in ids},{'processing'})
                web._stop.set();release.set();web._wake.set()
                for t in threads:t.join(5);self.assertFalse(t.is_alive())
            self.assertEqual({self.lib.entry(s)['status'] for s in ids},{'ready'})
        finally:
            release.set();web._stop.set();web._wake.set()
            for t in threads:t.join(5)
            web._stop.clear()
    def test_visual_limit_is_four_globally_across_three_files(self):
        image=self.lib.directory/'frame.png';image.write_bytes(self.png)
        barrier=threading.Barrier(4);lock=threading.Lock();active=peak=0
        def request(client,content,expected):
            nonlocal active,peak
            with lock:active+=1;peak=max(peak,active)
            barrier.wait(timeout=5)
            with lock:active-=1
            return [{'id':ident,'description':'A test frame.','ocr':[],'uncertainty':''} for ident in sorted(expected)]
        def one(n):
            sid='source-'+str(n);selected=[(sid+':f'+str(i),float(i),image) for i in range(32)]
            return prepare_visuals(self.lib,sid,'video',selected,'TEST_KEY',lambda *a,**kw:None)
        with patch('mediamind.library.visual_ingestion.request_frames',side_effect=request):
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:self.assertEqual(list(pool.map(one,range(3))),[32]*3)
        self.assertEqual(peak,4)
    def test_custom_category_persists_and_upload_uses_it_without_collection(self):
        response=self.client.post('/api/categories',json={'name':'  Paintings & Crafts  '},headers=self.headers)
        self.assertEqual(response.status_code,200);self.assertEqual(response.json()['category'],'paintings & crafts')
        self.assertIn('paintings & crafts',self.client.get('/api/state').json()['categories'])
        response=self.client.post('/api/uploads',json={'filename':'craft.png','category':'paintings & crafts'},headers=self.headers)
        self.assertEqual(response.status_code,200)
        uid=response.json()['upload_id']
        result=self.client.put('/api/uploads/'+uid+'/content',content=self.png,headers=self.headers)
        self.assertEqual(result.status_code,200)
        self.assertEqual(self.lib.entry(result.json()['source_id'])['category'],'paintings & crafts')
        from mediamind.library.library_service import Library
        self.assertIn('paintings & crafts',Library(self.lib.directory).categories())
        invalid=self.client.post('/api/categories',json={'name':'  '},headers=self.headers)
        self.assertEqual(invalid.status_code,400)

    def test_delete_hides_media_and_evidence_and_releases_upload_slot(self):
        sid,pid=self.indexed()
        r=self.client.post('/api/sources/'+sid+'/delete',json={},headers=self.headers)
        self.assertTrue(r.json()['removed']);self.assertEqual(self.client.get('/media/'+sid).status_code,404)
        self.assertIsNone(self.lib.passage(pid));self.assertNotIn(sid,self.lib.allowed())
        self.assertEqual(self.client.get('/api/state').json()['sources'],[])
        self.assertTrue(r.json()['original_retained'])
