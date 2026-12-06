"""Controlled host IPv6 listener for QEMU SLIRP guest: never forwards traffic."""
import socket, socketserver, json, time, threading
from pathlib import Path
lock=threading.Lock()
class Handler(socketserver.StreamRequestHandler):
 def handle(self):
  self.request.settimeout(15)
  line=self.rfile.readline(80)
  valid={('WABI_IPV6_'+x+'\n').encode():x for x in ('before','during','after')}
  if line not in valid:return
  stage=valid[line]
  with lock:
   with Path('controlled-ipv6-peer.jsonl').open('a') as f:
    f.write(json.dumps({'stage':stage,'address':self.client_address[0],'time':time.time(),'payload':line.decode().strip()})+'\n')
  self.wfile.write(('WABI_IPV6_ECHO_'+stage+'\n').encode())
class IPv6Server(socketserver.ThreadingTCPServer):
 address_family=socket.AF_INET6
 allow_reuse_address=True
 daemon_threads=True
if __name__=='__main__':
 with IPv6Server(('::1',18445),Handler) as server:server.serve_forever()
