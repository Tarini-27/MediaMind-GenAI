"""Wall-clock timing persistence; unknown historical stages remain unknown."""
import json,unittest
from unittest.mock import patch
from tests_team import test_workspace as fixture
from mediamind.library.processing_timing import begin,finish,stage,summary

class TimingTests(unittest.TestCase):
 setUp=fixture.WorkspaceTests.setUp
 tearDown=fixture.WorkspaceTests.tearDown
 upload=fixture.WorkspaceTests.upload
 indexed=fixture.WorkspaceTests.indexed
 def test_all_six_stage_times_persist_and_overlap_is_not_summed(self):
  sid=self.upload()
  with patch('mediamind.library.processing_timing.time.time',return_value=100.):begin(self.lib,sid)
  with self.lib.db() as d:
   d.execute('UPDATE workspace_processing_time SET uploaded_at=95,queued_at=96 WHERE source_id=?',(sid,))
   for i in range(1,7):d.execute('INSERT INTO workspace_stage_time VALUES(?,?,?,?,?,?,?)',(sid,i,'Stage '+str(i),100,110,10,'complete'))
  with patch('mediamind.library.processing_timing.time.time',return_value=120.):finish(self.lib,sid,'complete')
  value=summary(self.lib,sid)
  self.assertEqual(value['processing_seconds'],20.)
  self.assertEqual(value['after_upload_seconds'],25.)
  self.assertEqual(value['queue_seconds'],4.)
  self.assertEqual(len(value['steps']),6)
  self.assertEqual(sum(s['seconds'] for s in value['steps']),60.)
 def test_older_sources_show_only_known_legacy_times(self):
  sid=self.upload()
  with self.lib.db() as d:
   d.execute('DELETE FROM workspace_processing_time WHERE source_id=?',(sid,)) # Simulate an upload predating timing capture.
   d.execute('INSERT INTO stages VALUES(?,?,?,?)',(sid,'speech','complete',json.dumps({'seconds':4.2})))
  value=summary(self.lib,sid)
  self.assertFalse(value['recorded']);self.assertIsNone(value['processing_seconds'])
  self.assertEqual(value['steps'][1]['seconds'],4.2)
  self.assertIsNone(value['steps'][3]['seconds'])
 def test_failed_stage_is_recorded_and_retry_clears_old_stage_times(self):
  sid=self.upload();begin(self.lib,sid)
  with self.assertRaises(ValueError):
   with stage(self.lib,sid,4):raise ValueError('failure')
  finish(self.lib,sid,'failed');self.assertEqual(summary(self.lib,sid)['steps'][3]['status'],'failed')
  begin(self.lib,sid);self.assertIsNone(summary(self.lib,sid)['steps'][3]['seconds'])
