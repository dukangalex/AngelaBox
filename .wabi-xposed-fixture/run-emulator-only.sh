#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "$0")" && pwd)"
ADB="${ADB:-adb}"
[ "${WABI_DISPOSABLE_EMULATOR:-}" = 1 ] || { echo "Refusing without WABI_DISPOSABLE_EMULATOR=1 for a disposable test emulator"; exit 1; }
[ "$("$ADB" shell getprop ro.kernel.qemu | tr -d '\r')" = 1 ] || { echo 'Not a disposable Android emulator'; exit 1; }
"$ADB" shell pm path io.chainbox.app.isolated | grep -q '^package:' || { echo 'Isolated target not installed'; exit 1; }
if "$ADB" shell pm path org.lsposed.manager 2>/dev/null | grep -q '^package:'; then echo 'Manager package already exists; refusing to install'; exit 1; fi
"$ADB" install "$HERE/fixture-v2.apk" | tee "$HERE/install.txt"
trap '"$ADB" uninstall org.lsposed.manager >/dev/null || true' EXIT
for mode in correct wrong; do
  "$ADB" logcat -c
  if [ "$mode" = correct ]; then wrong=false; else wrong=true; fi
  "$ADB" shell am start -W -n org.lsposed.manager/.ProbeActivity --ez wrongDescriptor "$wrong" | tee "$HERE/start-$mode.txt"
  "$ADB" logcat -d -s WabiXposedFixture:I XposedProvider:W '*:S' > "$HERE/result-$mode.log"
  grep -Eq 'WabiXposedFixture: caller_uid=[0-9]+ response=rejected([[:space:]]|$)' "$HERE/result-$mode.log" || { echo "Synthetic caller was not rejected for $mode"; exit 1; }
  grep -Eq 'XposedProvider: rejected binder from uid=[0-9]+' "$HERE/result-$mode.log" || { echo "No identity rejection evidence for $mode"; exit 1; }
  if grep -q 'response=non_null' "$HERE/result-$mode.log"; then echo "Unexpected accepted synthetic caller"; exit 1; fi
done
