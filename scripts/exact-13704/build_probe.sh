#!/usr/bin/env bash
# Builds only the synthetic helper, not AngelaBox. Disposable debug signing key.
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_HOME:-$HOME/Android/Sdk}"
BT="${BUILD_TOOLS:-$SDK/build-tools/36.0.0}"
JAR="${ANDROID_JAR:-$SDK/platforms/android-36/android.jar}"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/classes" "$TMP/dex" "$TMP/assets"
cp probe-https/controlled-vpn.json "$TMP/assets/"
"$BT/aapt" package -f -M AndroidManifest.xml -I "$JAR" -A "$TMP/assets" -F "$TMP/helper.apk"
javac -source 8 -target 8 -classpath "$JAR" -d "$TMP/classes" ProbeActivity.java Ipv6ProbeActivity.java SyntheticProvider.java
"$BT/d8" --lib "$JAR" --min-api 24 --output "$TMP/dex" $(find "$TMP/classes" -name '*.class')
python3 - "$TMP" <<'PYZIP'
import sys,pathlib,zipfile
p=pathlib.Path(sys.argv[1])
with zipfile.ZipFile(p/'helper.apk','a') as z:z.write(p/'dex/classes.dex','classes.dex')
PYZIP
keytool -genkeypair -keystore "$TMP/debug.jks" -storepass android -keypass android -alias test -keyalg RSA -keysize 2048 -validity 30 -dname 'CN=Disposable probe only' >/dev/null 2>&1
"$BT/zipalign" -f 4 "$TMP/helper.apk" "$TMP/aligned.apk"
"$BT/apksigner" sign --ks "$TMP/debug.jks" --ks-pass pass:android --out probe-https/https-probe.apk "$TMP/aligned.apk"
"$BT/apksigner" verify --verbose probe-https/https-probe.apk
