import socket,socketserver,threading,select,json,time,ssl
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
loglock=threading.Lock()
def log(kind,**kw):
 with loglock:
  with open('controlled-network.jsonl','a') as f:f.write(json.dumps(dict(time=time.time(),kind=kind,**kw))+'\n')
class HTTP(BaseHTTPRequestHandler):
 def do_GET(self):
  log('https',path=self.path,host=self.headers.get('Host'))
  data=(Path('probe-https/controlled-vpn.json').read_bytes() if self.path=='/controlled-vpn.json' else b'ANGELABOX_ARM64_HTTPS_OK\n');self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def log_message(self,*args):pass
class Socks(socketserver.BaseRequestHandler):
 def handle(self):
  def read(n):
   out=b''
   while len(out)<n:
    b=self.request.recv(n-len(out))
    if not b:raise EOFError()
    out+=b
   return out
  upstream=None
  try:
   ver,n=read(2);methods=read(n);assert ver==5 and 0 in methods;self.request.sendall(b'\x05\x00');ver,cmd,_,typ=read(4);assert ver==5 and cmd==1
   if typ==1:host=socket.inet_ntoa(read(4))
   elif typ==3:host=read(read(1)[0]).decode()
   elif typ==4:host=socket.inet_ntop(socket.AF_INET6,read(16))
   else:raise ValueError(typ)
   port=int.from_bytes(read(2),'big');log('socks_connect',host=host,port=port)
   # A synthetic IPv6 destination, answered locally: never forward elsewhere.
   if typ==4 and host=='fd00:1234:5678::68' and port==18444:
    self.request.sendall(b'\x05\x00\x00\x01\x7f\x00\x00\x01\x00\x00')
    self.request.settimeout(10)
    request=read(len(b'WABI_IPV6_during\n'))
    if request!=b'WABI_IPV6_during\n':raise ValueError('invalid IPv6 probe payload')
    log('ipv6_echo',host=host,port=port,payload='WABI_IPV6_during')
    self.request.sendall(b'WABI_IPV6_ECHO_during\n');return
   # Test-only endpoint; never proxy arbitrary destinations.
   if host not in ('10.123.45.67','probe.wabi.invalid') or port!=18443:raise ValueError('not test destination')
   if Path('controlled-peer-offline.flag').exists():
    log('socks_test_outage',host=host,port=port)
    self.request.sendall(b'\x05\x01\x00\x01\x00\x00\x00\x00\x00\x00')
    return
   upstream=socket.create_connection(('127.0.0.1',18443),timeout=8);self.request.sendall(b'\x05\x00\x00\x01\x7f\x00\x00\x01\x00\x00');total=[0,0]
   while True:
    ready,_,_=select.select([self.request,upstream],[],[],20)
    if not ready:break
    for src in ready:
     b=src.recv(65536)
     if not b:log('socks_close',up=total[0],down=total[1]);return
     dst=upstream if src is self.request else self.request;total[0 if src is self.request else 1]+=len(b);dst.sendall(b)
  except Exception as e:log('socks_error',error=repr(e))
  finally:
   if upstream:upstream.close()
class TCP(socketserver.ThreadingTCPServer):allow_reuse_address=True;daemon_threads=True
http=ThreadingHTTPServer(('127.0.0.1',18443),HTTP);tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain('probe-https/cert.pem','probe-https/key.pem');http.socket=tls.wrap_socket(http.socket,server_side=True)
threading.Thread(target=http.serve_forever,daemon=True).start();plain=ThreadingHTTPServer(('127.0.0.1',18137),HTTP);threading.Thread(target=plain.serve_forever,daemon=True).start();log('servers_started');TCP(('127.0.0.1',18138),Socks).serve_forever()
