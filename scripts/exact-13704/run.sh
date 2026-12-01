#!/usr/bin/env bash
set -euo pipefail
mkdir -p evidence
adb() { timeout --signal=TERM 45 /usr/bin/adb "$@"; }
PEER=''
collect() {
  result=$?
  trap - EXIT
  adb logcat -d > evidence/final-logcat.txt 2>&1 || true
  adb logcat -d -b crash > evidence/crash-logcat.txt 2>&1 || true
  adb shell dumpsys activity activities > evidence/final-activity.txt 2>&1 || true
  adb shell dumpsys package io.chainbox.app.isolated > evidence/final-package.txt 2>&1 || true
  adb exec-out screencap -p > evidence/final-screen.png 2>/dev/null || true
  if test -f scripts/exact-13704/controlled-network.jsonl; then cp scripts/exact-13704/controlled-network.jsonl evidence/controlled-peer.jsonl; fi
  if test -n "$PEER"; then kill "$PEER" 2>/dev/null || true; fi
  printf '{"script_exit":%s,"release_approved":false}\n' "$result" > evidence/script-result.json
  exit "$result"
}
trap collect EXIT
adb shell getprop > evidence/getprop.txt
adb shell getprop ro.product.cpu.abilist | grep arm64-v8a
adb shell getprop ro.dalvik.vm.native.bridge | tee evidence/native-bridge.txt
adb install -r -t --no-streaming target.apk | tee evidence/install.txt
grep -q Success evidence/install.txt
adb shell dumpsys package io.chainbox.app.isolated > evidence/package.txt
grep -q 'versionCode=13704' evidence/package.txt
adb logcat -c
adb shell am start -W -n io.chainbox.app.isolated/io.nekohasekai.sfa.compose.MainActivity | tee evidence/launch.txt
sleep 15
adb shell pidof io.chainbox.app.isolated | tee evidence/pid.txt
PID=$(tr -d '\r\n' < evidence/pid.txt)
test -n "$PID"
adb shell dumpsys activity activities > evidence/activity.txt
adb shell uiautomator dump /sdcard/ui.xml
adb pull /sdcard/ui.xml evidence/ui.xml
adb exec-out screencap -p > evidence/screen.png
adb logcat -d > evidence/logcat.txt
grep -q 'Status: ok' evidence/launch.txt
if grep -E 'Fatal signal|FATAL EXCEPTION|Undefined instruction|UnsatisfiedLinkError|panic:' evidence/logcat.txt; then echo 'Native or Java crash blocks target acceptance'; exit 1; fi
grep -q 'io.chainbox.app.isolated' evidence/ui.xml
adb shell run-as io.chainbox.app.isolated cat /proc/$PID/maps > evidence/native-maps.txt
grep -E 'libgojni|libbox' evidence/native-maps.txt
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
python3 scripts/exact-13704/controlled_validation.py > evidence/controlled-ui-log.txt 2>&1
