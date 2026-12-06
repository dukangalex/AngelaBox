"""Host-only checks of restricted synthetic SOCKS UDP fixture; no Android result."""
import json,os,pathlib,socket,subprocess,sys,tempfile,time,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class UdpFixtureTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory(prefix='udp-peer-'); cls.cwd=pathlib.Path(cls.tmp.name)
  (cls.cwd/'probe-https').symlink_to(ROOT/'probe-https',target_is_directory=True)
  env=dict(os.environ,WABI_UDP_ADVERTISE='127.0.0.1')
  cls.proc=subprocess.Popen([sys.executable,str(ROOT/'controlled_network.py')],cwd=cls.cwd,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  for _ in range(100):
   if cls.proc.poll() is not None:raise RuntimeError('fixture exited')
   try:
    with socket.create_connection(('127.0.0.1',18138),timeout=.1):break
   except OSError:time.sleep(.05)
  else:raise RuntimeError('fixture not ready')
 @classmethod
 def tearDownClass(cls):cls.proc.terminate();cls.proc.wait(timeout=5);cls.tmp.cleanup()
 def associate(self):
  t=socket.create_connection(('127.0.0.1',18138),timeout=2);t.settimeout(2);t.sendall(b'\x05\x01\x00');self.assertEqual(t.recv(2),b'\x05\x00');t.sendall(b'\x05\x03\x00\x01\x00\x00\x00\x00\x00\x00')
  reply=b''
  while len(reply)<10:
   chunk=t.recv(10-len(reply))
   if not chunk:raise AssertionError('short associate response')
   reply+=chunk
  self.assertEqual(reply[:4],b'\x05\x00\x00\x01');return t,(socket.inet_ntoa(reply[4:8]),int.from_bytes(reply[8:10],'big'))
 def packet(self,host='10.123.45.68',port=18553,payload=b'WABI_UDP_during',frag=0):return b'\0\0'+bytes([frag,1])+socket.inet_aton(host)+port.to_bytes(2,'big')+payload
 def test_udp_echo_is_restricted(self):
  tcp,addr=self.associate()
  with tcp,socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
   udp.settimeout(.3)
   for data in [self.packet(host='10.123.45.67'),self.packet(port=53),self.packet(payload=b'BAD'),self.packet(frag=1),b'bad']:
    udp.sendto(data,addr)
    with self.assertRaises(socket.timeout):udp.recvfrom(1024)
   data=self.packet();udp.sendto(data,addr);reply,src=udp.recvfrom(1024)
   self.assertEqual(src,addr);self.assertEqual(reply,data[:10]+b'WABI_ECHO_WABI_UDP_during')
  rows=[json.loads(l) for l in (self.cwd/'controlled-network.jsonl').read_text().splitlines()]
  self.assertTrue(any(r.get('kind')=='udp_echo' and r.get('payload')=='WABI_UDP_during' for r in rows))
  self.assertEqual(sum(r.get('kind')=='udp_rejected' for r in rows),5)
if __name__=='__main__':unittest.main()
