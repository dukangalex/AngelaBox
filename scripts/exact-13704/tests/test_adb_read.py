import sys, pathlib, unittest, subprocess as sp
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from adb_read import retryable_read,invoke
class AdbReadTests(unittest.TestCase):
 def test_no_mutation_replay(self):
  for args in [('shell','input','keyevent','KEYCODE_ENTER'),('shell','am','start','-n','foo'),('install','-r','foo'),('shell','ip','-4','rule','add','priority','1'),('logcat','-c')]:
   self.assertFalse(retryable_read(args),args)
 def test_known_reads(self):
  for args in [('exec-out','cat','/sdcard/exact-ui.xml'),('shell','dumpsys','connectivity'),('logcat','-d'),('shell','ip','-4','route','get','10.123.45.67','uid','10143')]:
   self.assertTrue(retryable_read(args),args)
 @patch.dict('os.environ',{'ANDROID_SERIAL':'vsock:13704:5555'})
 @patch('adb_read.time.sleep')
 @patch('adb_read.sp.run')
 def test_read_recovery(self,run,sleep):
  fail=sp.CompletedProcess([],1,b'',b'error: device offline\n');good=sp.CompletedProcess([],0,b'<hierarchy/>',b'')
  run.side_effect=[fail,good,good]
  self.assertEqual(invoke(('exec-out','cat','/sdcard/exact-ui.xml')).stdout,b'<hierarchy/>')
  self.assertEqual(run.call_count,3)
  self.assertEqual(run.call_args_list[1].args[0],['adb','connect','vsock:13704:5555'])
 @patch('adb_read.sp.run')
 def test_uncertain_mutation_not_retried(self,run):
  run.return_value=sp.CompletedProcess([],1,b'',b'error: device offline\n')
  self.assertEqual(invoke(('shell','input','keyevent','KEYCODE_ENTER')).returncode,1)
  self.assertEqual(run.call_count,1)
 @patch.dict('os.environ',{'ANDROID_SERIAL':'vsock:13704:5555'})
 @patch('adb_read.time.sleep')
 @patch('adb_read.sp.run')
 def test_bounded_failure(self,run,sleep):
  run.return_value=sp.CompletedProcess([],1,b'',b'error: device offline\n')
  self.assertEqual(invoke(('logcat','-d')).returncode,1)
  self.assertEqual(run.call_count,13)
if __name__=='__main__':unittest.main()
