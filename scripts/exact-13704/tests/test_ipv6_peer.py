"""Host-only SOCKS IPv6 framing and exact synthetic-target restrictions."""
import json,pathlib,socket,subprocess,sys,tempfile,time,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class IPv6PeerTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(prefix='ipv6-peer-');cls.cwd=pathlib.Path(cls.tmp.name)
  (cls.cwd/'probe-https').symlink_to(ROOT/'probe-https',target_is_directory=True)
  cls.proc=subprocess.Popen([sys.executable,str(ROOT/'controlled_network.py')],cwd=cls.cwd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  deadline=time.monotonic()+5
  while time.monotonic()<deadline:
   if cls.proc.poll() is not None:raise RuntimeError('peer exited')
   try:
    with socket.create_connection(('127.0.0.1',18138),timeout=.2):return
   except OSError:time.sleep(.05)
  raise RuntimeError('peer not ready')
 @classmethod
 def tearDownClass(cls):cls.proc.terminate();cls.proc.wait(timeout=5);cls.tmp.cleanup()
 def connect(self,host='fd00:1234:5678::68',port=18444):
  s=socket.create_connection(('127.0.0.1',18138),timeout=3);s.settimeout(3)
  s.sendall(b'\x05\x01\x00');self.assertEqual(s.recv(2),b'\x05\x00')
  s.sendall(b'\x05\x01\x00\x04'+socket.inet_pton(socket.AF_INET6,host)+port.to_bytes(2,'big'));return s
 def test_a_echo_and_receipt(self):
  with self.connect() as s:
   self.assertEqual(s.recv(10),b'\x05\x00\x00\x01\x7f\x00\x00\x01\x00\x00');s.sendall(b'WABI_IPV6_during\n');self.assertEqual(s.recv(1024),b'WABI_IPV6_ECHO_during\n')
  rows=[json.loads(x) for x in (self.cwd/'controlled-network.jsonl').read_text().splitlines()]
  self.assertTrue(any(r.get('kind')=='ipv6_echo' and r.get('host')=='fd00:1234:5678::68' for r in rows))
 def test_b_wrong_destination_rejected(self):
  for host,port in [('fd00:1234:5678::69',18444),('fd00:1234:5678::68',443),('::1',18444)]:
   with self.subTest(host=host,port=port),self.connect(host,port) as s:self.assertEqual(s.recv(10),b'')
 def test_c_wrong_payload_rejected(self):
  with self.connect() as s:
   self.assertEqual(s.recv(10)[1],0);s.sendall(b'BAD_IPV6_during!!');s.shutdown(socket.SHUT_WR);self.assertEqual(s.recv(1024),b'')
 def test_d_ipv6_config(self):
  cfg=json.loads((ROOT/'probe-https/controlled-vpn.json').read_text());self.assertIn('fdfe:dcba:9876::1/126',cfg['inbounds'][0]['address'])
if __name__=='__main__':unittest.main()
