"""Bounded transport recovery for reads only; never replay a UI or service mutation."""
import os, subprocess as sp, time

def retryable_read(args):
    if args[:2] == ('logcat', '-d'):
        return True
    if args[:1] == ('exec-out',):
        return args[1:2] in (('cat',), ('screencap',))
    if args[:1] != ('shell',):
        return False
    return args[1:2] in (('getprop',), ('dumpsys',), ('pidof',)) or args[1:5] in (
        ('ip', '-4', 'rule', 'show'), ('ip', '-4', 'route', 'show'),
        ('ip', '-4', 'route', 'get'), ('ip', '-6', 'route', 'get')) or args[1:] == ('ip', '-o', 'addr', 'show') or args[1:] == ('cmd','package','list','packages','-U','org.wabi.httpsprobe')

def invoke(args, timeout=120):
    result=sp.run(['adb',*args],capture_output=True,timeout=timeout)
    # A dropped transport does not imply any target action failed. Only repeat reads.
    error=result.stderr.decode(errors='replace')
    if result.returncode and retryable_read(args) and any(x in error for x in ('device offline','device not found','no devices/emulators found','closed')):
        serial=os.environ.get('ANDROID_SERIAL','')
        if not serial:
            return result
        for attempt in range(6):
            print('Recover transport for read only',args,attempt,flush=True)
            sp.run(['adb','connect',serial],capture_output=True,timeout=10)
            time.sleep(2)
            result=sp.run(['adb',*args],capture_output=True,timeout=timeout)
            if result.returncode == 0:
                break
    return result
