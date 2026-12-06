"""Assertions for the unchanged APK's controlled recovery lifecycle tests."""
import json,re

def require_tun(interfaces, present):
    found=bool(re.search(r'^\d+:\s+tun\d+(?:@[^ ]+)?\s',interfaces,re.M))
    if found != present:
        raise RuntimeError('Unexpected TUN presence: '+str(found))

def require_probe_route(text):
    if not re.search(r'\bdev tun\d+\b',text):
        raise RuntimeError('Independent probe route is not via TUN: '+text)

def require_recovery_peer(text):
    rows=[json.loads(line) for line in text.splitlines() if line.strip()]
    paths=[r.get('path') for r in rows if r.get('kind')=='https']
    for path in ['/during','/recovered','/restarted']:
        if paths.count(path)!=1:
            raise RuntimeError('Missing/duplicate controlled HTTPS receipt '+path)
    if any(p in paths for p in ['/before','/peer-unavailable','/after','/after-second-stop']):
        raise RuntimeError('Unexpected controlled HTTPS receipt outside successful windows')
    if not any(r.get('kind')=='socks_test_outage' for r in rows):
        raise RuntimeError('No peer-side outage receipt')
    return rows
