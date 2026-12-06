import json,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from recovery_checks import require_tun,require_probe_route,require_recovery_peer
class RecoveryChecksTest(unittest.TestCase):
 def test_tun_detected(self):require_tun('7: tun0    inet 172.19.0.1/30 scope global tun0',True)
 def test_tun_missing(self):require_tun('5: eth0    inet 10.0.2.15/24',False)
 def test_tun_alias(self):require_tun('8: tun1@if0 inet 1.2.3.4/32',True)
 def test_tun_not_mentioned(self):
  with self.assertRaises(RuntimeError):require_tun('log mentions tun0',True)
 def test_leftover_tun_rejected(self):
  with self.assertRaises(RuntimeError):require_tun('7: tun0    inet 172.19.0.1/30',False)
 def test_route(self):require_probe_route('10.123.45.67 dev tun0 table 1020 uid 10143')
 def test_route_other(self):
  with self.assertRaises(RuntimeError):require_probe_route('10.123.45.67 dev eth0')
 def rows(self):return [{'kind':'https','path':p} for p in ['/during','/recovered','/restarted']]+[{'kind':'socks_test_outage'}]
 def check(self,rows):return require_recovery_peer('\n'.join(json.dumps(r) for r in rows))
 def test_valid_peer(self):self.check(self.rows())
 def test_missing_receipt(self):
  with self.assertRaises(RuntimeError):self.check(self.rows()[1:])
 def test_missing_outage(self):
  with self.assertRaises(RuntimeError):self.check(self.rows()[:-1])
 def test_duplicate_receipt(self):
  with self.assertRaises(RuntimeError):self.check(self.rows()+[{'kind':'https','path':'/during'}])
 def test_forbidden_windows(self):
  for p in ['/before','/peer-unavailable','/after','/after-second-stop']:
   with self.subTest(path=p),self.assertRaises(RuntimeError):self.check(self.rows()+[{'kind':'https','path':p}])
if __name__=='__main__':unittest.main()
