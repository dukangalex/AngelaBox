#!/usr/bin/env python3
"""Disposable Lineage ARM64 VM: bounded readiness; exact APK remains unchanged."""
import subprocess as sp, pathlib as P, time, socket, os, json, hashlib, platform
E=P.Path('evidence'); E.mkdir(exist_ok=True)
TARGET='9a071caec85f288276e2d6777d6cfa91146aec59101d2ea61ecf73e58931fb74'
assert hashlib.sha256(P.Path('target.apk').read_bytes()).hexdigest()==TARGET
assert platform.machine() in ('aarch64','arm64'), 'Requires ARM64 host'
state={'boot':False,'installed':False,'launched':False,'vpn_validated':False,'release_approved':False,'apk_sha256':TARGET,'route':'ARM64 guest without native bridge'}
def run(args,timeout=12):
 try:
  r=sp.run(args,capture_output=True,timeout=timeout);return r.returncode,(r.stdout+r.stderr).decode(errors='replace')
 except sp.TimeoutExpired as x:return 124,((x.stdout or b'')+(x.stderr or b'')).decode(errors='replace')+' TIMEOUT'
accel=['-machine','virt,gic-version=3,highmem=off','-cpu','host','-accel','kvm'] if os.access('/dev/kvm',os.R_OK|os.W_OK) else ['-machine','virt','-cpu','max,pauth-impdef=on','-accel','tcg,tb-size=512,thread=multi']
cmd=['qemu-system-aarch64',*accel,'-m','4096','-smp','4','-device','virtio-blk-pci,drive=vda,bootindex=0','-drive','file=lineage-system.raw,if=none,id=vda,format=raw','-device','virtio-blk-pci,drive=vdb','-drive','file=LineageOS_on_arm64.utm/Data/vdb.qcow2,if=none,id=vdb','-drive','if=pflash,unit=0,file=/usr/share/AAVMF/AAVMF_CODE.fd,format=raw,readonly=on','-drive','if=pflash,unit=1,file=lineage-vars.fd,format=raw','-device','virtio-net-pci,netdev=net0','-netdev','user,id=net0,hostfwd=tcp:127.0.0.1:5555-:5555','-device','virtio-gpu-pci','-display','none','-device','qemu-xhci,id=usb-bus','-device','usb-tablet,bus=usb-bus.0','-device','usb-kbd,bus=usb-bus.0','-device','virtio-rng-pci','-device','virtio-serial-pci','-chardev','socket,id=console,path=/tmp/exact-console.sock,server=on,wait=off,logfile=evidence/console.txt','-device','virtconsole,chardev=console','-serial','file:evidence/serial.txt','-monitor','unix:/tmp/exact-monitor.sock,server=on,wait=off']
if os.access('/dev/vhost-vsock',os.R_OK|os.W_OK):cmd+=['-device','vhost-vsock-pci,guest-cid=13704']
(E/'qemu-command.json').write_text(json.dumps(cmd));print('Starting ARM64 guest',flush=True)
p=sp.Popen(cmd,stdout=open(E/'qemu-out.txt','w'),stderr=open(E/'qemu-err.txt','w'))
try:
 end=time.monotonic()+1200;last_console=0;last_snapshot=0
 with open(E/'readiness.txt','w',buffering=1) as log:
  while time.monotonic()<end:
   if p.poll() is not None:raise RuntimeError('QEMU exited '+str(p.returncode))
   if time.monotonic()-last_snapshot>120 and P.Path('/tmp/exact-monitor.sock').exists():
    try:
     with socket.socket(socket.AF_UNIX) as monitor:
      monitor.settimeout(2);monitor.connect('/tmp/exact-monitor.sock');monitor.recv(4096)
      monitor.sendall(b'screendump evidence/guest-latest.ppm\ninfo status\n');time.sleep(.2)
      with open(E/'monitor-state.txt','a') as f:f.write(monitor.recv(8192).decode(errors='replace'))
    except OSError:pass
    last_snapshot=time.monotonic()
   if time.monotonic()-last_console>15 and P.Path('/tmp/exact-console.sock').exists():
    try:
     with socket.socket(socket.AF_UNIX) as s:
      s.settimeout(2);s.connect('/tmp/exact-console.sock');s.sendall(b'\x03\nsetprop ro.hw_timeout_multiplier 50; setprop ro.setupwizard.mode DISABLED; setprop service.adb.tcp.port 5555; setprop ctl.start adbd; settings put global ethernet_on 1; getprop ro.hw_timeout_multiplier; getprop ro.setupwizard.mode; getprop sys.boot_completed; ip -4 addr show eth0\n');time.sleep(.5)
    except OSError:pass
    last_console=time.monotonic()
   run(['adb','connect','127.0.0.1:5555'],5)
   if os.access('/dev/vhost-vsock',os.R_OK|os.W_OK):run(['adb','connect','vsock:13704:5555'],5)
   rc,devices=run(['adb','devices']);log.write(devices)
   online=[x.split()[0] for x in devices.splitlines() if x.endswith('\tdevice')]
   # Prefer non-IP control: a VPN transition can close the TCP transport.
   online.sort(key=lambda x: not x.startswith('vsock:'))
   for dev in online:
    rc,out=run(['adb','-s',dev,'shell','getprop','sys.boot_completed'],10);log.write(dev+' BOOT '+out+'\n')
    if rc==0 and out.strip()=='1':
     rc,services=run(['adb','-s',dev,'shell','service','check','package']);rc2,activity=run(['adb','-s',dev,'shell','service','check','activity'])
     if rc==0 and rc2==0 and 'Service package: found' in services and 'Service activity: found' in activity:
      os.environ['ANDROID_SERIAL']=dev;state['boot']=True;break
   if state['boot']:break
   time.sleep(8)
 if not state['boot']:raise RuntimeError('ARM64 environment readiness timed out; no APK conclusion')
 rc,abi=run(['adb','shell','getprop','ro.product.cpu.abilist']);rc,bridge=run(['adb','shell','getprop','ro.dalvik.vm.native.bridge'])
 (E/'abi-native.txt').write_text(abi+'\nbridge='+bridge)
 if 'arm64-v8a' not in abi or bridge.strip() not in ('','0'):raise RuntimeError('Not an un-translated ARM64 guest')
 # Early console-started adbd can inherit init's pre-derive_classpath environment.
 # Restart only this disposable guest's adbd after boot, then verify Java shell paths.
 (E/'shell-env-before.txt').write_text(run(['adb','shell','printenv'],15)[1])
 with socket.socket(socket.AF_UNIX) as console:
  console.settimeout(3);console.connect('/tmp/exact-console.sock')
  console.sendall(b'\x03\nsetprop ctl.restart adbd\n');time.sleep(1)
 run(['adb','disconnect'],8)
 ready_end=time.monotonic()+90
 while time.monotonic()<ready_end:
  run(['adb','connect',os.environ['ANDROID_SERIAL']],5)
  rc,env=run(['adb','shell','printenv'],12)
  (E/'shell-env-after.txt').write_text(env)
  if rc==0 and any(x.startswith('BOOTCLASSPATH=') and len(x)>16 for x in env.splitlines()):break
  time.sleep(3)
 else:raise RuntimeError('Post-boot adbd lacks BOOTCLASSPATH; no target conclusion')
 (E/'selected-control-transport.json').write_text(json.dumps({'serial':os.environ['ANDROID_SERIAL'],'non_ip':os.environ['ANDROID_SERIAL'].startswith('vsock:')}))
 print('Boot and shell classpath ready; running exact target validation',flush=True)
 result=sp.run(['timeout','--signal=TERM','1200','bash','scripts/exact-13704/run.sh'])
 state['installed']=(E/'install.txt').exists() and 'Success' in (E/'install.txt').read_text()
 state['launched']=(E/'foreground-verified.txt').exists()
 vpn=json.loads((E/'vpn-result.json').read_text()) if (E/'vpn-result.json').exists() else {}
 state['vpn_validated']=bool(vpn) and vpn.get('translation_only') is False and all(vpn.get(k) is True for k in ('import','vpn_start','controlled_https_before_failed','controlled_https_during_success','vpn_stop','controlled_https_after_failed'))
 recovery=json.loads((E/'recovery-result.json').read_text()) if (E/'recovery-result.json').exists() else {}
 state['controlled_recovery_validated']=all(recovery.get(k) is True for k in ('peer_refusal_observed','vpn_retained_during_peer_refusal','https_recovered_without_manual_restart','second_ui_start','second_independent_probe_via_tun','second_ui_stop_tun_removed'))
 if result.returncode:raise RuntimeError('Validation stopped with '+str(result.returncode))
 backup=json.loads((E/'backup-result.json').read_text()) if (E/'backup-result.json').exists() else {}
 state['controlled_backup_validated']=bool(backup.get('profile_roundtrip'))
 if not state['controlled_backup_validated']:raise RuntimeError('Missing controlled backup/restore proof')
finally:
 (E/'native-summary.json').write_text(json.dumps(state,indent=2))
 (E/'native-final-crash.txt').write_text(run(['adb','logcat','-d','-b','crash'],8)[1]) if state['boot'] else None
 try:
  with socket.socket(socket.AF_UNIX) as s:
   s.settimeout(2);s.connect('/tmp/exact-monitor.sock');s.recv(4096);s.sendall(b'screendump evidence/guest-final.ppm\n');time.sleep(1);s.recv(8192)
 except OSError:pass
 p.terminate()
 try:p.wait(10)
 except sp.TimeoutExpired:p.kill();p.wait()
print(json.dumps(state),flush=True)
