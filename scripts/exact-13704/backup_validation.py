#!/usr/bin/env python3
"""Disposable exact-APK test: synthetic profile -> local backup -> clear -> restore.
UI evidence required at each step. pm clear is ONLY for this disposable guest.
"""
import json, pathlib, subprocess as sp, time, xml.etree.ElementTree as ET
from ui_target import select_bounds
from adb_read import invoke
E=pathlib.Path('evidence'); E.mkdir(exist_ok=True)
PKG='io.chainbox.app.isolated'; ACT=PKG+'/io.nekohasekai.sfa.compose.MainActivity'

def adb(*args,timeout=90):
 r=invoke(args,timeout=timeout)
 if r.returncode: raise RuntimeError(f'adb {args}: '+r.stderr.decode(errors='replace'))
 return r.stdout.decode(errors='replace')

def ui(name):
 adb('shell','uiautomator','dump','/sdcard/backup-ui.xml')
 text=adb('exec-out','cat','/sdcard/backup-ui.xml')
 (E/(name+'.xml')).write_text(text); root=ET.fromstring(text)
 print(name,[(n.get('package'),n.get('text'),n.get('content-desc'),n.get('bounds')) for n in root.iter('node') if n.get('text') or n.get('content-desc')],flush=True)
 try: (E/(name+'.png')).write_bytes(sp.check_output(['adb','exec-out','screencap','-p'],timeout=45))
 except Exception as e: print('screenshot unavailable',str(e),flush=True)
 return root

def has(root,labels,package=None):
 return any((n.get('text') in labels or n.get('content-desc') in labels) and (not package or n.get('package')==package) for n in root.iter('node'))
def tap(root,labels,package=None):
 # Require unique displayed hit and expected owning package where known.
 nodes=[n for n in root.iter('node') if n.get('enabled')=='true' and (n.get('text') in labels or n.get('content-desc') in labels) and (not package or n.get('package')==package)]
 matches={n.get('bounds') for n in nodes}
 if len(matches)!=1: raise RuntimeError('Ambiguous/missing choice '+repr(labels)+' '+repr(matches))
 x1,y1,x2,y2=select_bounds(ET.fromstring('<hierarchy>'+''.join(ET.tostring(n,encoding='unicode') for n in nodes)+'</hierarchy>'),labels)
 adb('shell','input','tap',str((x1+x2)//2),str((y1+y2)//2))
def wait(name,labels,package=None,seconds=150):
 end=time.monotonic()+seconds; i=0
 while time.monotonic()<end:
  root=ui(name+'-'+str(i));i+=1
  if has(root,labels,package):return root
  time.sleep(3)
 raise RuntimeError('Missing expected UI '+repr(labels))
def swipe():adb('shell','input','swipe','180','485','180','170','500')
def find_scroll(name,labels,package=PKG):
 for i in range(5):
  root=ui(name+'-'+str(i))
  if has(root,labels,package):return root
  swipe();time.sleep(2)
 raise RuntimeError('No expected option after bounded scrolling '+repr(labels))
def backup_paths():
 # /sdcard is commonly a symlink: explicitly traverse the directory itself.
 # Record both the storage root and find output; failure is never a pass.
 root_info=adb('shell','ls','-ld','/sdcard','/sdcard/.')
 (E/'backup-storage-root.txt').write_text(root_info)
 raw=adb('shell','find','/sdcard/.','-name','AngelaBox-backup.zip','-type','f')
 (E/'backup-find.txt').write_text(raw)
 return [x.strip() for x in raw.splitlines() if x.strip().startswith('/sdcard/./')]

def initial():
 root=wait('start',{'Dashboard','Check Update'},PKG)
 if has(root,{'Check Update'},PKG):
  tap(root,{'No, thanks'},PKG); root=wait('dashboard',{'Dashboard'},PKG)
 return root
def open_backup(root):
 if not has(root,{'Dashboard'},PKG): raise RuntimeError('Expected dashboard')
 tap(root,{'Settings'},PKG)
 root=find_scroll('settings',{'Backup and Restore','备份与恢复'})
 tap(root,{'Backup and Restore','备份与恢复'},PKG)
 return wait('backup-page',{'备份与恢复'},PKG)


def main():
 root=initial()
 adb('install','-r','-t','scripts/exact-13704/probe-https/https-probe.apk')
 adb('shell','am','start','-W','-a','android.intent.action.VIEW','-d','content://org.wabi.httpsprobe.fixture/controlled.json','-t','application/octet-stream','--grant-read-uri-permission','-n',ACT)
 root=wait('import-dialog',{'Import','导入'},PKG);tap(root,{'Import','导入'},PKG)
 time.sleep(5); ui('after-import');adb('shell','input','keyevent','4')
 root=wait('imported-dashboard',{'controlled-vpn'},PKG)
 root=open_backup(root)
 root=find_scroll('local-backup',{'备份数据到本地'})
 tap(root,{'备份数据到本地'},PKG)
 root=wait('export-password',{'Backup password (optional)','备份口令（可选）'},PKG)
 # Synthetic data only, no actual secrets. Leave optional encryption unset; scope is plaintext roundtrip.
 tap(root,{'Continue','继续'},PKG)
 root=wait('create-document',{'Save','保存'},seconds=150)
 # Only use a picker control belonging to the Android document UI, not another app.
 packages={n.get('package') for n in root.iter('node') if n.get('text') in {'Save','保存'} and n.get('enabled')=='true'}
 if len(packages)!=1 or next(iter(packages)) not in {'com.android.documentsui','com.google.android.documentsui'}:raise RuntimeError('Unexpected document picker Save owner '+repr(packages))
 tap(root,{'Save','保存'},next(iter(packages)))
 root=wait('export-return',{'备份与恢复'},PKG)
 # Verify that a nonempty backup exists in disposable guest external storage before resetting.
 end=time.monotonic()+90; paths=[]
 while time.monotonic()<end:
  paths=backup_paths()
  if len(paths)==1:break
  time.sleep(3)
 if len(paths)!=1:raise RuntimeError('Backup file not uniquely found '+repr(paths))
 adb('pull',paths[0],str(E/'synthetic-backup.zip'))
 import zipfile,hashlib
 p=E/'synthetic-backup.zip'
 if not p.stat().st_size or not zipfile.is_zipfile(p):raise RuntimeError('Exported file is not a ZIP')
 with zipfile.ZipFile(p) as z:
  bad=z.testzip(); names=z.namelist()
  if bad:raise RuntimeError('ZIP integrity failure '+bad)
  (E/'backup-zip-index.json').write_text(json.dumps({'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'entries':names},indent=2))
 # Reset only the disposable test app; exported local file is outside app data.
 result=adb('shell','pm','clear',PKG)
 if 'Success' not in result:raise RuntimeError('Disposable reset did not succeed')
 (E/'disposable-reset.txt').write_text(result)
 adb('shell','am','start','-W','-n',ACT)
 root=initial()
 if has(root,{'controlled-vpn'},PKG):raise RuntimeError('Synthetic profile still present after clear')
 (E/'cleared-dashboard.xml').write_text(ET.tostring(root,encoding='unicode'))
 root=open_backup(root)
 root=find_scroll('local-restore',{'通过文件恢复数据'})
 tap(root,{'通过文件恢复数据'},PKG)
 # Wait for a known system picker, then scroll its listing rather than repeatedly
 # observing the first viewport (where alphabetically later files are invisible).
 root=wait('open-document-ready',{'Show roots'},seconds=150)
 packages={n.get('package') for n in root.iter('node') if n.get('content-desc')=='Show roots'}
 if len(packages)!=1 or next(iter(packages)) not in {'com.android.documentsui','com.google.android.documentsui'}:raise RuntimeError('Unexpected document picker owner '+repr(packages))
 picker=next(iter(packages))
 root=find_scroll('open-document',{'AngelaBox-backup.zip'},package=picker)
 packages={n.get('package') for n in root.iter('node') if n.get('text')=='AngelaBox-backup.zip'}
 if len(packages)!=1 or next(iter(packages)) not in {'com.android.documentsui','com.google.android.documentsui'}:raise RuntimeError('Unexpected document picker file owner '+repr(packages))
 tap(root,{'AngelaBox-backup.zip'},next(iter(packages)))
 root=wait('restored-dashboard',{'controlled-vpn'},PKG,seconds=180)
 (E/'backup-result.json').write_text(json.dumps({'apk':'13704','synthetic_profile_imported':True,'local_backup_created':True,'zip_integrity':True,'disposable_app_data_cleared':True,'synthetic_profile_visible_after_restore':True,'scope':'one unencrypted local backup and restore after disposable app data clear; profile visible, config bytes and other settings not independently compared','profile_roundtrip':True},indent=2))
 print('CONTROLLED_LOCAL_BACKUP_RESTORE_PROFILE_VISIBLE',flush=True)

if __name__=='__main__':main()
