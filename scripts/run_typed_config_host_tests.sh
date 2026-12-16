#!/usr/bin/env bash
# Host-only Go -> JVM integration. Does not load Android JNI or approve kernel provenance.
# KERNEL_SOURCE must point to the kernel input selected by the caller.
# CI must establish an audited immutable pin separately; this helper grants no trust.
set -euo pipefail
: "${KERNEL_SOURCE:?set KERNEL_SOURCE to the intended kernel module root}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
kernel="$(cd "$KERNEL_SOURCE" && pwd)"
[[ -f "$kernel/go.mod" ]] || { echo 'kernel go.mod missing' >&2; exit 2; }
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
(
 cd "$kernel"
 go version
 sha256sum go.mod go.sum
 go build -mod=readonly -tags with_utls -ldflags=-checklinkname=0 -o "$tmp/checkconfig-host" "$root/scripts/fixtures/typed-config-check/main.go"
)
sha256sum "$tmp/checkconfig-host"
export ANGELABOX_CHECKCONFIG_HOST="$tmp/checkconfig-host"
cd "$root"
# Additional Gradle arguments permit CI/local resource constraints without changing the project.
./gradlew --no-daemon :app:testDebugUnitTest \
 --tests io.nekohasekai.sfa.utils.Gate93TypedHostIntegrationTest \
 --tests io.nekohasekai.sfa.utils.Gate94ProductionHostIntegrationTest "$@"
