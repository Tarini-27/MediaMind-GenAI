"""Full single-image ingestion contract with model calls mocked, not billed."""
import hashlib,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from mediamind.library.library_service import Library,LibraryError
from mediamind.library.import_pipeline import prepare
from mediamind.library.passage_contract import SearchData
from evaluation.role2_recall import recall_at_5

class PipelineTests(unittest.TestCase):
    def test_image_extracts_original_language_visual_and_both_text_indexes(self):
        with tempfile.TemporaryDirectory() as folder:
            lib=Library(folder);b=io.BytesIO();Image.new('RGB',(30,30),'blue').save(b,format='PNG');data=b.getvalue()
            sha=hashlib.sha256(data).hexdigest();sid='s_'+sha;filename=sid+'.png';(lib.media/filename).write_bytes(data)
            with lib.db() as db:
                db.execute('INSERT INTO sources VALUES(?,?,?,?)',(sid,filename,sha,json.dumps({'media_type':'image','has_audio':False,'language':'mr'})))
                db.execute('INSERT INTO workspace_sources(source_id,title,category,saved,status) VALUES(?,?,?,?,?)',(sid,'Recipe','food',1,'processing'))
            def stage(name):
                def run(**kwargs):
                    with lib.db() as db:db.execute('INSERT OR REPLACE INTO stages VALUES(?,?,?,?)',(sid,name,'complete','{}'))
                return run
            def generate(client,endpoint,payload):
                self.assertEqual(endpoint,'responses')
                if payload['model']=='openai/gpt-4.1-mini':
                    value={'is_recipe':False,'title':'Broccoli recipe card','title_evidence_ids':[sid+':f0:visual'],
                           'summary':'A recipe card mentions broccoli.',
                           'summary_evidence_ids':[sid+':f0:visual'], 'ingredients':[], 'steps':[], 'key_points':[],
                           'category_fields':{f['name']:{'value':None,'evidence_ids':[]} for f in lib.category_schema('food')['fields']}}
                    return {'status':'completed','output_text':json.dumps(value)}
                self.assertEqual(payload['model'],'google/gemini-3.1-flash-lite')
                value={'frames':[{'id':'F0','description':'A recipe card.',
                    'ocr':[{'text':'ब्रोकली घाला.','language':'mr','english_translation':'Add broccoli.'}],'uncertainty':''}]}
                return {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(value)}]}]}
            def embed_local(**kwargs):
                with lib.db() as db:
                    for r in db.execute('SELECT id FROM evidence').fetchall():
                        db.execute('INSERT OR REPLACE INTO text_vectors VALUES(?,?,?,?)',(r['id'],'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2',384,np.ones(384,dtype='<f4').tobytes()))
            def embed_context(library,model,*args,**kwargs):
                with library.db() as db:
                    rows=db.execute('SELECT id FROM rag_chunks').fetchall()
                    for r in rows:db.execute('INSERT OR REPLACE INTO chunk_vectors VALUES(?,?,?,?)',(r['id'],model,2,np.ones(2,dtype='<f4').tobytes()))
                return len(rows)
            with patch('mediamind.library.import_pipeline.dense.speech',side_effect=stage('speech')), \
                patch('mediamind.library.import_pipeline.dense.frame_vectors',side_effect=stage('frame_embeddings')), \
                patch('mediamind.library.import_pipeline.dense.text_vectors',side_effect=embed_local), \
                patch('mediamind.library.import_pipeline.OpenRouter.request',autospec=True,side_effect=generate), \
                patch('mediamind.library.import_pipeline.OpenRouter.embed',side_effect=lambda texts:[[1.]*1536 for t in texts]), \
                patch('mediamind.library.context_chunks.embed_chunks',side_effect=embed_context):
                prepare(lib,sid,'TEST_KEY')
            with lib.db() as db:
                db.execute("UPDATE workspace_sources SET status='ready' WHERE source_id=?",(sid,))
                evidence=db.execute('SELECT id,kind,text,details FROM evidence').fetchall()
                self.assertEqual(db.execute('SELECT count(*) FROM text_vectors').fetchone()[0],4)
            ocr=next(r for r in evidence if r['kind']=='ocr');self.assertEqual(ocr['text'],'ब्रोकली घाला.')
            p=lib.passage(ocr['id']);self.assertIsNone(p.seconds);self.assertEqual(p.kind,'visible_text')
            self.assertEqual(json.loads(ocr['details'])['english_translation'],'Add broccoli.')
    def test_video_keeps_one_fps_grid_and_adds_between_second_scene_change(self):
        import av
        with tempfile.TemporaryDirectory() as folder:
            lib=Library(folder);path=lib.media/'scene.mp4'
            with av.open(str(path),'w') as container:
                stream=container.add_stream('mpeg4',rate=10);stream.width=64;stream.height=64;stream.pix_fmt='yuv420p'
                for i in range(30):
                    array=np.full((64,64,3),0 if i<3 else 255,dtype=np.uint8)
                    frame=av.VideoFrame.from_ndarray(array,format='rgb24')
                    for packet in stream.encode(frame):container.mux(packet)
                for packet in stream.encode():container.mux(packet)
            sha=hashlib.sha256(path.read_bytes()).hexdigest();sid='s_'+sha
            with lib.db() as db:
                db.execute('INSERT INTO sources VALUES(?,?,?,?)',(sid,path.name,sha,json.dumps({'media_type':'video','has_audio':False})))
            phases=[]
            with patch('mediamind.library.import_pipeline.dense.speech',side_effect=RuntimeError('stop after sampling')):
                with self.assertRaisesRegex(RuntimeError,'stop after sampling'):
                    prepare(lib,sid,'',lambda text,**kw:phases.append((text,kw)))
            selected=sorted(int(p.stem) for p in (lib.directory/'staging'/sid).glob('*.png'))
            self.assertEqual(selected,[0,3,10,20])
            with lib.db() as db:self.assertEqual(db.execute('SELECT count(*) FROM frames').fetchone()[0],30)
            self.assertTrue(any(kw.get('step')==2 for _,kw in phases))

    def test_recall_definition_duplicates_and_negative_queries(self):
        self.assertAlmostEqual(recall_at_5(['a','a','b','x','y','c'],['a','b','c']),2/3)
        self.assertIsNone(recall_at_5([],[]))
        self.assertEqual(recall_at_5([],['a']),0)
if __name__=='__main__':unittest.main()
