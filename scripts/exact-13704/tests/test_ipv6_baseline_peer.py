import unittest,subprocess,socket,time,tempfile,pathlib,json,sys
PEER=pathlib.Path(__file__).resolve().parent.parent/'controlled_ipv6_peer.py'
class ControlledV6Peer(unittest.TestCase):
 def test_stage_specific_echo_and_refusal(self):
  with tempfile.TemporaryDirectory() as d:
   p=subprocess.Popen([sys.executable,str(PEER)],cwd=d)
   try:
    for n in range(50):
     try: s=socket.create_connection(('::1',18445),timeout=.2);s.close();break
     except OSError:time.sleep(.1)
    else:self.fail('listener did not start')
    for stage in ('before','during','after'):
     with socket.create_connection(('::1',18445),timeout=2) as s:
      s.sendall(('WABI_IPV6_'+stage+'\n').encode())
      self.assertEqual(s.recv(100),('WABI_IPV6_ECHO_'+stage+'\n').encode())
    with socket.create_connection(('::1',18445),timeout=2) as s:
     s.sendall(b'WABI_IPV6_other\n');self.assertEqual(s.recv(100),b'')
    rows=[json.loads(x) for x in pathlib.Path(d,'controlled-ipv6-peer.jsonl').read_text().splitlines()]
    self.assertEqual([r['stage'] for r in rows],['before','during','after'])
   finally:p.terminate();p.wait(timeout=5)
if __name__=='__main__':unittest.main()
