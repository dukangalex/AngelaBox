#!/usr/bin/env python3
"""Controlled fixture only. Uses unchanged target APK and normal Android UI import/VPN consent."""
import subprocess as sp,time,pathlib,re,xml.etree.ElementTree as ET,json,os
from ui_target import select_bounds, runtime_permission_kind, focused_permission_button, known_deprecation_bounds, dashboard_idle, labelled_switch, system_explicit_screen
from adb_read import invoke
from recovery_checks import require_tun, require_probe_route, require_recovery_peer
E=pathlib.Path('evidence'); E.mkdir(exist_ok=True)
PKG='io.chainbox.app.isolated';ACT=PKG+'/io.nekohasekai.sfa.compose.MainActivity'
def adb(*a,timeout=120,check=True):
 r=invoke(a,timeout=timeout)
 if check and r.returncode:raise RuntimeError((a,r.stderr.decode(errors='replace')))
 return r.stdout.decode(errors='replace')
def save(name):
 (E/(name+'-logcat.txt')).write_text(adb('logcat','-d'))
 (E/(name+'-connectivity.txt')).write_text(adb('shell','dumpsys','connectivity'))
 (E/(name+'-interfaces.txt')).write_text(adb('shell','ip','-o','addr','show'))
 (E/(name+'.png')).write_bytes(sp.check_output(['adb','exec-out','screencap','-p'],timeout=30))
def ui(name):
 adb('shell','uiautomator','dump','/sdcard/exact-ui.xml')
 text=adb('exec-out','cat','/sdcard/exact-ui.xml'); (E/(name+'.xml')).write_text(text)
 root=ET.fromstring(text)
 print(name,[(n.get('text'),n.get('content-desc'),n.get('bounds')) for n in root.iter('node') if n.get('text') or n.get('content-desc')],flush=True)
 return root
def tap(root,labels,service_fab=False):
 x1,y1,x2,y2=select_bounds(root,labels,service_fab)
 print('tap',labels,(x1,y1,x2,y2),flush=True)
 adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
def wait_label(name,labels,seconds=120):
 end=time.monotonic()+seconds;i=0
 while time.monotonic()<end:
  root=ui(name+'-'+str(i));i+=1
  if any(n.get('text') in labels or n.get('content-desc') in labels for n in root.iter('node')):return root
  time.sleep(2)
 raise RuntimeError('Expected visible label missing '+repr(labels))
def wait_dashboard_idle(name,seconds=120):
 end=time.monotonic()+seconds;i=0
 while time.monotonic()<end:
  root=ui(name+'-'+str(i));i+=1
  if dashboard_idle(root):return root
  time.sleep(2)
 raise RuntimeError('Target dashboard did not reach Idle and Start')
def probe(stage,expected):
 adb('shell','am','force-stop','org.wabi.httpsprobe');adb('logcat','-c')
 adb('shell','am','start','-n','org.wabi.httpsprobe/.ProbeActivity','--es','url','https://probe.wabi.invalid:18443/'+stage)
 end=time.monotonic()+30;text=''
 while time.monotonic()<end:
  text=adb('logcat','-d','-s','WabiHttpsProbe:I','*:S')
  if 'WABI_HTTPS_PROBE_' in text or 'WABI_HTTPS_FAILED_' in text:break
  time.sleep(1)
 (E/(stage+'-probe.txt')).write_text(text);save(stage)
 if expected not in text:raise RuntimeError('Unexpected HTTPS probe result at '+stage+': '+text)
# Decline optional auto-update checking in this disposable guest via the visible UI.
# Do not alter target preferences/DB behind the UI or let a first-run prompt obscure import.
r=ui('initial-target-ui')
if any(n.get('text')=='Check Update' for n in r.iter('node')):
 tap(r,{'No, thanks'});r=wait_label('update-declined',{'Dashboard'})
# Explicit dual-stack scenario in this disposable guest only. The default
# disable-IPv6 posture is preserved as evidence from the preceding failed run.
tap(r,{'Settings'})
r=wait_label('settings-open',{'System Explicit'});tap(r,{'System Explicit'})
# Never scroll until the target subpage has actually rendered. On slow guests
# an early swipe can land on a different settings row while navigation is pending.
end=time.monotonic()+120;i=0
while time.monotonic()<end:
 r=ui('explicit-page-'+str(i));i+=1
 if system_explicit_screen(r):break
 time.sleep(2)
else:raise RuntimeError('System Explicit page did not open')
for scroll_step in range(12):
 r=ui('ipv6-setting-'+str(scroll_step))
 if not system_explicit_screen(r):raise RuntimeError('Left System Explicit page; refusing to scroll')
 if any(n.get('package')==PKG and n.get('text')=='禁用 IPv6' for n in r.iter('node')):break
 adb('shell','input','swipe','180','480','180','180','400')
else:raise RuntimeError('IPv6 setting not visible')
xy,checked=labelled_switch(r,'禁用 IPv6');save('ipv6-setting-before')
if not checked:raise RuntimeError('Unexpected initial IPv6 setting: not disabled')
mode=os.environ.get('IPV6_MODE','')
if mode not in ('default','toggle_off'):raise RuntimeError('Invalid mode')
if mode=='toggle_off':
 x1,y1,x2,y2=xy;adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
 for attempt in range(8):
  r=ui('ipv6-enabled-'+str(attempt));_,checked=labelled_switch(r,'禁用 IPv6')
  if not checked:break
  time.sleep(1)
 else:raise RuntimeError('IPv6 UI toggle did not change')
else:
 r=ui('ipv6-default-verified');_,checked=labelled_switch(r,'禁用 IPv6')
 if not checked:raise RuntimeError('Default switch changed unexpectedly')
save('ipv6-setting-after')
adb('shell','input','keyevent','4');adb('shell','input','keyevent','4')
r=wait_label('dual-stack-dashboard',{'Dashboard'})
print(adb('install','-r','-t','scripts/exact-13704/probe-https/https-probe.apk'))
probe('before','WABI_HTTPS_FAILED_')
uid_text=adb('shell','cmd','package','list','packages','-U','org.wabi.httpsprobe')
(E/'probe-app-uid.txt').write_text(uid_text)
uid_match=re.search(r'package:org\.wabi\.httpsprobe\s+uid:(\d+)',uid_text)
if not uid_match or int(uid_match.group(1)) < 10000:raise RuntimeError('Cannot establish independent probe UID: '+uid_text)
probe_uid=uid_match.group(1)
def ipv6_observe(stage):
 route=invoke(('shell','ip','-6','route','get','fec0::2','uid',probe_uid),timeout=45)
 (E/('ipv6-'+stage+'-route.txt')).write_bytes(b'rc='+str(route.returncode).encode()+b'\nstdout:\n'+route.stdout+b'\nstderr:\n'+route.stderr)
 adb('shell','am','force-stop','org.wabi.httpsprobe');adb('logcat','-c')
 adb('shell','am','start','-n','org.wabi.httpsprobe/.Ipv6ProbeActivity','--es','stage',stage)
 end=time.monotonic()+40;text=''
 while time.monotonic()<end:
  text=adb('logcat','-d','-s','WabiIpv6Probe:I','*:S')
  if 'WABI_IPV6_OK_'+stage in text or 'WABI_IPV6_FAILED_'+stage in text:break
  time.sleep(1)
 (E/('ipv6-'+stage+'-probe.txt')).write_text(text);save('ipv6-'+stage)
 if not ('WABI_IPV6_OK_'+stage in text or 'WABI_IPV6_FAILED_'+stage in text):raise RuntimeError('Missing IPv6 probe result: '+stage)
 peer=pathlib.Path('scripts/exact-13704/controlled-ipv6-peer.jsonl')
 rows=[json.loads(x) for x in peer.read_text().splitlines()] if peer.exists() else []
 received=any(x.get('stage')==stage and x.get('payload')=='WABI_IPV6_'+stage for x in rows)
 ok='WABI_IPV6_OK_'+stage in text
 (E/('ipv6-'+stage+'-result.json')).write_text(json.dumps({'mode':mode,'stage':stage,'success':ok,'peer_received':received,'uid':probe_uid,'scope':'single IPv6 TCP endpoint at QEMU slirp host alias; not general IPv6 internet or leak protection'},indent=2))
 if ok!=received:raise RuntimeError('Probe/peer result mismatch at '+stage)
 if stage in ('before','after') and not (ok and received):raise RuntimeError('No working controlled IPv6 baseline at '+stage)
 return ok
ipv6_observe('before')

adb('shell','am','start','-W','-a','android.intent.action.VIEW','-d','content://org.wabi.httpsprobe.fixture/controlled.json','-t','application/octet-stream','--grant-read-uri-permission','-n',ACT)
r=wait_label('import-confirm',{'Import','导入'});save('import-dialog');tap(r,{'Import','导入'})
time.sleep(5);r=ui('after-import');save('after-import')
# Import normally opens the profile editor. Back returns to dashboard; never writes internal app DB.
adb('shell','input','keyevent','4');time.sleep(2)
r=wait_label('dashboard',{'Start','启动','开始'});save('dashboard')
# Test-only JDWP observation of the exact unmodified debuggable APK. Class and
# method signature were checked against its own dex; an absent capture is not
# interpreted as a product failure. Only synthetic fixture data is captured.
debugger=None
try:
 pid=adb('shell','pidof',PKG).strip().split()[0]
 if not pid.isdigit():raise RuntimeError('Invalid target PID')
 adb('forward','tcp:18704','jdwp:'+pid)
 log=open(E/'jdwp-capture.log','w',buffering=1)
 debugger=sp.Popen(['java','--add-modules','jdk.jdi','-cp','scripts/exact-13704','CaptureRuntimeConfig','18704',str(E)],stdout=log,stderr=sp.STDOUT)
 deadline=time.monotonic()+40
 while time.monotonic()<deadline and not (E/'jdwp-ready.txt').exists() and debugger.poll() is None:time.sleep(.5)
 if not (E/'jdwp-ready.txt').exists():raise RuntimeError('JDWP debugger did not attach before VPN start')
except Exception as exc:
 (E/'jdwp-setup-error.txt').write_text(repr(exc))
 print('JDWP capture unavailable',repr(exc),flush=True)
tap(r,{'Start','启动','开始'},service_fab=True)
# Use normal keyboard focus/activation for system permission buttons. The previous
# guest rejected touch at the notification button as occluded by its system dim
# layer. Do not disable touch security, grant permissions via shell, or bypass UI.
def activate_permission(root, name, package, resource_id, labels):
 for focus_step in range(8):
  if focused_permission_button(root,package,resource_id,labels):
   print('activate focused system permission',name,flush=True)
   adb('shell','input','keyevent','KEYCODE_ENTER')
   return
  adb('shell','input','keyevent','KEYCODE_TAB')
  root=ui(name+'-focus-'+str(focus_step))
 raise RuntimeError('System permission button did not receive verified keyboard focus '+name)
end=time.monotonic()+240; seen=set(); attempted=set(); i=0; r=None; warning_dismissed=False
while time.monotonic()<end:
 r=ui('vpn-transition-'+str(i)); i+=1
 nodes=list(r.iter('node'))
 permission=runtime_permission_kind(r)
 vpn=any(n.get('package')=='com.android.vpndialogs' for n in nodes)
 warning=known_deprecation_bounds(r)
 if warning is not None and not warning_dismissed:
  # Informational dialog observed in the exact target. Acknowledge once through UI.
  (E/'observed-deprecation-warning.xml').write_text(ET.tostring(r,encoding='unicode'))
  x1,y1,x2,y2=warning
  adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
  warning_dismissed=True
 elif permission:
  if permission not in attempted:
   # Android ACCESS_LOCAL_NETWORK is grouped as nearby devices in this guest.
   # The controlled SOCKS peer is local; grant only the exact observed target prompt.
   activate_permission(r,permission,'com.android.permissioncontroller',
    'com.android.permissioncontroller:id/permission_allow_button',{'Allow'})
   attempted.add(permission)
 elif vpn:
  seen.update(attempted & {'notification','local-network'})
  if 'vpn' not in attempted:
   choices=[n for n in nodes if n.get('package')=='com.android.vpndialogs' and n.get('text') in {'OK','确定'} and n.get('enabled')=='true']
   if len(choices)!=1: raise RuntimeError('Ambiguous VPN consent control')
   activate_permission(r,'vpn','com.android.vpndialogs',choices[0].get('resource-id'),{'OK','确定'})
   attempted.add('vpn')
 elif any(n.get('package')==PKG and (n.get('text') in {'Stop','停止','Started','已启动','Running'} or n.get('content-desc') in {'Stop','停止','Started','已启动','Running'}) for n in nodes):
  if 'vpn' not in attempted: raise RuntimeError('VPN consent was not observed')
  seen.add('vpn')
  break
 time.sleep(2)
else: raise RuntimeError('VPN did not reach running UI after permission handling')
(E/'permission-transitions.json').write_text(json.dumps(sorted(seen)))
save('vpn-running')
(E/'control-ip-rules-during.txt').write_text(adb('shell','ip','-4','rule','show'))
(E/'control-ip-route-during.txt').write_text(adb('shell','ip','-4','route','show','table','137'))
(E/'probe-app-uid.txt').write_text(adb('shell','cmd','package','list','packages','-U','org.wabi.httpsprobe'))
uid_text=(E/'probe-app-uid.txt').read_text()
uid_match=re.search(r'package:org\.wabi\.httpsprobe\s+uid:(\d+)',uid_text)
if not uid_match or int(uid_match.group(1)) < 10000:
 raise RuntimeError('Cannot establish distinct non-root probe app UID: '+uid_text)
probe_uid=uid_match.group(1)
(E/'probe-route-during.txt').write_text(adb('shell','ip','-4','route','get','10.123.45.67','uid',probe_uid,check=False))
require_probe_route((E/'probe-route-during.txt').read_text())
interfaces=(E/'vpn-running-interfaces.txt').read_text();conn=(E/'vpn-running-connectivity.txt').read_text()
if '172.19.0.1/30' not in interfaces or not re.search(r'TRANSPORT_VPN|Transports: VPN',conn,re.I):raise RuntimeError('No matching VPN interface/network')
probe('during','WABI_HTTPS_PROBE_200_ANGELABOX_ARM64_HTTPS_OK')

# Observe the same independently based IPv6 endpoint while VPN runs; preserve success OR failure.
ipv6_observe('during')
# Simulate refusal by the synthetic SOCKS server only, not airplane mode or a
# physical interface switch. New helper process per probe avoids cached sockets.
# Never broaden the peer's single-destination allowlist or alter target settings.
outage_flag=pathlib.Path('scripts/exact-13704/controlled-peer-offline.flag')
try:
 outage_flag.write_text('controlled test outage, not an app preference\n')
 probe('peer-unavailable','WABI_HTTPS_FAILED_')
 require_tun((E/'peer-unavailable-interfaces.txt').read_text(),True)
 (E/'probe-route-peer-unavailable.txt').write_text(adb('shell','ip','-4','route','get','10.123.45.67','uid',probe_uid))
 require_probe_route((E/'probe-route-peer-unavailable.txt').read_text())
finally:
 outage_flag.unlink(missing_ok=True)
probe('recovered','WABI_HTTPS_PROBE_200_ANGELABOX_ARM64_HTTPS_OK')
require_tun((E/'recovered-interfaces.txt').read_text(),True)
(E/'probe-route-recovered.txt').write_text(adb('shell','ip','-4','route','get','10.123.45.67','uid',probe_uid))
require_probe_route((E/'probe-route-recovered.txt').read_text())

adb('shell','am','start','-W','-n',ACT);r=wait_label('stop-control',{'Stop','停止'});tap(r,{'Stop','停止'},service_fab=True)
wait_dashboard_idle('first-stop-idle');save('vpn-stopped')
if '172.19.0.1/30' in (E/'vpn-stopped-interfaces.txt').read_text():raise RuntimeError('VPN interface remained after stop')
probe('after','WABI_HTTPS_FAILED_')
ipv6_observe('after')
# Reuse imported profile and retained OS consent through ordinary target UI.
# Observe the exact dialog on each start; unknown prompts stop rather than bypass.
adb('shell','am','start','-W','-n',ACT)
r=wait_label('restart-control',{'Start','启动','开始'})
tap(r,{'Start','启动','开始'},service_fab=True)
end=time.monotonic()+180; warning_dismissed=False; i=0
while time.monotonic()<end:
 r=ui('second-start-'+str(i));i+=1
 warning=known_deprecation_bounds(r)
 if warning is not None and not warning_dismissed:
  x1,y1,x2,y2=warning
  adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
  warning_dismissed=True
 elif any(n.get('package')==PKG and (n.get('text') in {'Stop','停止','Started','已启动','Running'} or n.get('content-desc') in {'Stop','停止','Started','已启动','Running'}) for n in r.iter('node')):
  break
 time.sleep(2)
else:raise RuntimeError('Second UI start did not reach Running')
save('second-vpn-running')
require_tun((E/'second-vpn-running-interfaces.txt').read_text(),True)
(E/'probe-route-restarted.txt').write_text(adb('shell','ip','-4','route','get','10.123.45.67','uid',probe_uid))
require_probe_route((E/'probe-route-restarted.txt').read_text())
probe('restarted','WABI_HTTPS_PROBE_200_ANGELABOX_ARM64_HTTPS_OK')
adb('shell','am','start','-W','-n',ACT)
r=wait_label('second-stop-control',{'Stop','停止'});tap(r,{'Stop','停止'},service_fab=True)
wait_dashboard_idle('second-stop-idle');save('second-vpn-stopped')
require_tun((E/'second-vpn-stopped-interfaces.txt').read_text(),False)
probe('after-second-stop','WABI_HTTPS_FAILED_')
peer_text=pathlib.Path('scripts/exact-13704/controlled-network.jsonl').read_text()
peer=require_recovery_peer(peer_text)
(E/'recovery-result.json').write_text(json.dumps({'apk':'13704','peer_refusal_observed':True,'vpn_retained_during_peer_refusal':True,'https_recovered_without_manual_restart':True,'second_ui_start':True,'second_independent_probe_via_tun':True,'second_ui_stop_tun_removed':True,'scope':'synthetic SOCKS refusal/recovery and ordinary UI restart; not physical network switching, all protocols or kill switch'},indent=2))
if not any(x.get('kind')=='https' and x.get('path')=='/during' for x in peer):raise RuntimeError('Missing matching peer HTTPS receipt')
if any(x.get('kind')=='https' and x.get('path') in ['/before','/after'] for x in peer):raise RuntimeError('Unexpected HTTPS reached peer outside VPN window')
(E/'vpn-result.json').write_text(json.dumps({'apk':'13704','translation_only':adb('shell','getprop','ro.dalvik.vm.native.bridge').strip() not in ('','0'),'import':True,'vpn_start':True,'controlled_https_before_failed':True,'controlled_https_during_success':True,'vpn_stop':True,'controlled_https_after_failed':True},indent=2))
print('EXACT_13704_CONTROLLED_VPN_PASS',flush=True)
