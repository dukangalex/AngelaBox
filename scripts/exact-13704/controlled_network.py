import socket,socketserver,threading,select,json,time,ssl,os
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
def udp_associate(control):
 # Only a single controlled test endpoint and payload prefix; no arbitrary forwarding.
 relay=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); relay.bind(('127.0.0.1',0)); relay.settimeout(.4)
 host=os.environ.get('WABI_UDP_ADVERTISE','10.0.2.2')
 control.sendall(b'\x05\x00\x00\x01'+socket.inet_aton(host)+relay.getsockname()[1].to_bytes(2,'big'))
 log('udp_associate',address=host,port=relay.getsockname()[1]); client=None
 try:
  while True:
   readable,_,_=select.select([control,relay],[],[],.4)
   if control in readable:
    if not control.recv(1):break
    raise ValueError('unexpected TCP data')
   if relay not in readable:continue
   packet,src=relay.recvfrom(65535)
   if client is not None and src!=client:log('udp_rejected',reason='different_client');continue
   # RSV=0, FRAG=0, ATYP=IPv4, exact destination and port only.
   if len(packet)<10 or packet[:4]!=b'\x00\x00\x00\x01':log('udp_rejected',reason='invalid_header');continue
   dest=socket.inet_ntoa(packet[4:8]); port=int.from_bytes(packet[8:10],'big'); payload=packet[10:]
   if (dest,port)!=('10.123.45.68',18553) or not payload.startswith(b'WABI_UDP_') or len(payload)>128:
    log('udp_rejected',reason='destination_or_payload');continue
   client=src
   log('udp_echo',destination=dest,port=port,payload=payload.decode('ascii','backslashreplace'))
   relay.sendto(packet[:10]+b'WABI_ECHO_'+payload,src)
 finally:relay.close()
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
   ver,n=read(2);methods=read(n);assert ver==5 and 0 in methods;self.request.sendall(b'\x05\x00');ver,cmd,_,typ=read(4);assert ver==5 and cmd in (1,3)
   if typ==1:host=socket.inet_ntoa(read(4))
   elif typ==3:host=read(read(1)[0]).decode()
   elif typ==4:host=socket.inet_ntop(socket.AF_INET6,read(16))
   else:raise ValueError(typ)
   port=int.from_bytes(read(2),'big')
   if cmd==3:
    udp_associate(self.request);return
   log('socks_connect',host=host,port=port)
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
