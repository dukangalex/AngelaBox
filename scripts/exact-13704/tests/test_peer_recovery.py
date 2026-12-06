"""Host-only integration of the exact synthetic peer, never Android acceptance."""
import json,pathlib,socket,ssl,subprocess,sys,tempfile,time,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class PeerRecoveryTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(prefix='exact-peer-test-');cls.cwd=pathlib.Path(cls.tmp.name)
  (cls.cwd/'probe-https').symlink_to(ROOT/'probe-https',target_is_directory=True)
  cls.proc=subprocess.Popen([sys.executable,str(ROOT/'controlled_network.py')],cwd=cls.cwd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  deadline=time.monotonic()+5
  while time.monotonic()<deadline:
   if cls.proc.poll() is not None:raise RuntimeError('Peer exited; ports may be unavailable')
   try:
    with socket.create_connection(('127.0.0.1',18138),timeout=.2):break
   except OSError:time.sleep(.05)
  else:raise RuntimeError('Peer not ready')
 @classmethod
 def tearDownClass(cls):
  cls.proc.terminate();cls.proc.wait(timeout=5);cls.tmp.cleanup()
 def connect(self,host='probe.wabi.invalid',port=18443):
  s=socket.create_connection(('127.0.0.1',18138),timeout=3);s.settimeout(3)
  s.sendall(b'\x05\x01\x00');self.assertEqual(s.recv(2),b'\x05\x00')
  s.sendall(b'\x05\x01\x00\x03'+bytes([len(host)])+host.encode()+port.to_bytes(2,'big'))
  return s
 def https(self,path):
  with self.connect() as s:
   reply=b''
   while len(reply)<10:reply+=s.recv(10-len(reply))
   self.assertEqual(reply[1],0)
   context=ssl.create_default_context(cafile=str(ROOT/'probe-https/cert.pem'))
   with context.wrap_socket(s,server_hostname='probe.wabi.invalid') as tls:
    tls.sendall(('GET '+path+' HTTP/1.0\r\nHost: probe.wabi.invalid\r\n\r\n').encode())
    out=b''
    while True:
     data=tls.recv(4096)
     if not data:break
     out+=data
   self.assertIn(b'200 OK',out);self.assertIn(b'ANGELABOX_ARM64_HTTPS_OK',out)
 def test_a_success_outage_recovery(self):
  self.https('/host-before')
  flag=self.cwd/'controlled-peer-offline.flag'
  try:
   flag.write_text('test')
   with self.connect() as s:self.assertEqual(s.recv(10)[1],1)
  finally:flag.unlink(missing_ok=True)
  self.https('/host-recovered')
  rows=[json.loads(x) for x in (self.cwd/'controlled-network.jsonl').read_text().splitlines()]
  self.assertTrue(any(r.get('kind')=='socks_test_outage' for r in rows))
  self.assertEqual([r['path'] for r in rows if r.get('kind')=='https'],['/host-before','/host-recovered'])
 def test_b_destination_remains_restricted(self):
  for host,port in [('example.com',18443),('probe.wabi.invalid',443),('10.0.2.2',18443)]:
   with self.subTest(host=host,port=port),self.connect(host,port) as s:self.assertEqual(s.recv(10),b'')
if __name__=='__main__':unittest.main()
