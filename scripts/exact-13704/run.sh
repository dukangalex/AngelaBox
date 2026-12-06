#!/usr/bin/env bash
set -euxo pipefail
mkdir -p evidence
adb() { timeout --signal=TERM 45 /usr/bin/adb "$@"; }
PEER=''
IPV6_PEER=''
collect() {
  result=$?
  trap - EXIT
  adb shell pidof system_server > evidence/final-system-server-pid.txt 2>&1 || true
  adb shell service list > evidence/final-services.txt 2>&1 || true
  adb shell dumpsys dropbox --print system_server_watchdog > evidence/system-watchdog.txt 2>&1 || true
  adb logcat -d > evidence/final-logcat.txt 2>&1 || true
  adb logcat -d -b crash > evidence/crash-logcat.txt 2>&1 || true
  adb shell dumpsys activity activities > evidence/final-activity.txt 2>&1 || true
  adb shell dumpsys package io.chainbox.app.isolated > evidence/final-package.txt 2>&1 || true
  adb exec-out screencap -p > evidence/final-screen.png 2>/dev/null || true
  if test -f scripts/exact-13704/controlled-network.jsonl; then cp scripts/exact-13704/controlled-network.jsonl evidence/controlled-peer.jsonl; fi
  if test -f scripts/exact-13704/controlled-ipv6-peer.jsonl; then cp scripts/exact-13704/controlled-ipv6-peer.jsonl evidence/controlled-ipv6-peer.jsonl; fi
  if test -n "$IPV6_PEER"; then kill "$IPV6_PEER" 2>/dev/null || true; fi
  if test -n "$PEER"; then kill "$PEER" 2>/dev/null || true; fi
  printf '{"script_exit":%s,"release_approved":false}\n' "$result" > evidence/script-result.json
  exit "$result"
}
trap collect EXIT
# This disposable guest uses TCP ADB via the host-loopback alias. When VPN becomes
# default, TCP control may disconnect. This experimental rule is not proof of cause
# or successful mitigation; non-IP vsock is preferred. Pin ONLY root host-alias traffic;
# do not exempt the target package, probe app UID, or its synthetic destination.
# Record and fail closed if this narrow experimental control route cannot be installed.
test "$(adb shell id -u | tr -d '\r\n')" = 0
adb shell ip -4 route add 10.0.2.2/32 dev eth0 src 10.0.2.15 table 137
adb shell ip -4 rule add priority 9999 to 10.0.2.2/32 uidrange 0-0 lookup 137
adb shell ip -4 rule show > evidence/control-ip-rules-before.txt
adb shell ip -4 route show table 137 > evidence/control-ip-route-before.txt
grep -E '10\.0\.2\.2(/32)?' evidence/control-ip-rules-before.txt | grep -E 'uidrange 0-0' | grep -E '(lookup|table) 137'
grep -E '10\.0\.2\.2(/32)?.*dev eth0' evidence/control-ip-route-before.txt
# Isolated guest only: avoid a sleeping/locked display during ordinary UI validation.
# Disposable test guest provisioning only; target APK/data and VPN consent stay unchanged.
adb shell settings put global device_provisioned 1
adb shell settings put secure user_setup_complete 1
adb shell settings put secure tv_user_setup_complete 1
adb shell pm disable-user --user 0 org.lineageos.setupwizard > evidence/disable-setupwizard.txt 2>&1 || true
adb shell settings get global device_provisioned > evidence/guest-provisioning.txt
adb shell settings get secure user_setup_complete >> evidence/guest-provisioning.txt
adb shell getprop ro.hw_timeout_multiplier >> evidence/guest-provisioning.txt
adb shell getprop ro.config.low_ram >> evidence/guest-provisioning.txt
test "$(adb shell getprop ro.hw_timeout_multiplier | tr -d '\r\n')" = 50
adb shell svc power stayon true
adb shell settings put system screen_off_timeout 1800000
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell dumpsys power > evidence/power-before.txt
adb shell dumpsys window > evidence/window-before.txt
adb shell getprop > evidence/getprop.txt
adb shell getprop ro.product.cpu.abilist | grep arm64-v8a
adb shell getprop ro.dalvik.vm.native.bridge | tee evidence/native-bridge.txt
adb install -r -t --no-streaming target.apk | tee evidence/install.txt
grep -q Success evidence/install.txt
adb shell dumpsys package io.chainbox.app.isolated > evidence/package.txt
grep -q 'versionCode=13704' evidence/package.txt
adb logcat -c
adb shell pidof system_server > evidence/initial-system-server-pid.txt
timeout --signal=TERM 180 /usr/bin/adb shell am start -W -n io.chainbox.app.isolated/io.nekohasekai.sfa.compose.MainActivity | tee evidence/launch.txt
# Collect process/native state independently of foreground acceptance.
adb shell pidof io.chainbox.app.isolated > evidence/early-pid.txt || true
EARLY_PID=$(tr -d '\r\n' < evidence/early-pid.txt)
if test -n "$EARLY_PID"; then adb shell run-as io.chainbox.app.isolated cat /proc/$EARLY_PID/maps > evidence/early-native-maps.txt || true; fi
# TCG first-run class loading is slow. Observe foreground UI with a bounded retry.
python3 - <<'UIWAIT'
import subprocess as sp, time, pathlib as P
E=P.Path('evidence'); end=time.monotonic()+240; attempt=0
while time.monotonic()<end:
    attempt+=1
    sp.run(['adb','shell','input','keyevent','KEYCODE_WAKEUP'],timeout=15,check=False)
    sp.run(['adb','shell','wm','dismiss-keyguard'],timeout=15,check=False)
    r=sp.run(['adb','shell','uiautomator','dump','/sdcard/ui.xml'],capture_output=True,timeout=90)
    (E/f'ui-dump-{attempt}.txt').write_bytes(r.stdout+r.stderr)
    if r.returncode==0:
        text=sp.run(['adb','exec-out','cat','/sdcard/ui.xml'],capture_output=True,timeout=30).stdout
        (E/'ui.xml').write_bytes(text)
        if b'io.chainbox.app.isolated' in text:break
    time.sleep(3)
else:raise RuntimeError('Target foreground UI not ready; inspect guest/system evidence')
UIWAIT
adb shell pidof io.chainbox.app.isolated | tee evidence/pid.txt
PID=$(tr -d '\r\n' < evidence/pid.txt)
test -n "$PID"
adb shell dumpsys activity activities > evidence/activity.txt
adb shell dumpsys power > evidence/power-after.txt
adb shell dumpsys window > evidence/window-after.txt
adb exec-out screencap -p > evidence/screen.png
adb logcat -d > evidence/logcat.txt
grep -q 'Status: ok' evidence/launch.txt
if grep -E 'Fatal signal|FATAL EXCEPTION|Undefined instruction|UnsatisfiedLinkError|panic:' evidence/logcat.txt; then echo 'Native or Java crash blocks target acceptance'; exit 1; fi
grep -q 'io.chainbox.app.isolated' evidence/ui.xml
adb shell run-as io.chainbox.app.isolated cat /proc/$PID/maps > evidence/native-maps.txt
grep -E 'libgojni|libbox' evidence/native-maps.txt
adb shell pidof system_server > evidence/ui-system-server-pid.txt
cmp evidence/initial-system-server-pid.txt evidence/ui-system-server-pid.txt
printf 'foreground UI, native mapping and stable system_server observed\n' > evidence/foreground-verified.txt
rm -f scripts/exact-13704/controlled-peer-offline.flag
(cd scripts/exact-13704 && exec python3 controlled_network.py) > evidence/controlled-peer-stdout.txt 2>&1 &
PEER=$!
python3 - <<'PY'
import socket,time
end=time.monotonic()+10
while time.monotonic()<end:
 try:
  with socket.create_connection(('127.0.0.1',18137),timeout=1):break
 except OSError:time.sleep(.1)
else:raise RuntimeError('Controlled peer not ready')
PY
rm -f scripts/exact-13704/controlled-ipv6-peer.jsonl
(cd scripts/exact-13704 && exec python3 controlled_ipv6_peer.py) > evidence/controlled-ipv6-peer-stdout.txt 2>&1 &
IPV6_PEER=$!
python3 - <<'IPV6READY'
import socket,time
for i in range(100):
 try:
  with socket.create_connection(('::1',18445),timeout=1):break
 except OSError:time.sleep(.1)
else:raise RuntimeError('Controlled host IPv6 listener unavailable')
IPV6READY
python3 scripts/exact-13704/controlled_validation.py > evidence/controlled-ui-log.txt 2>&1
