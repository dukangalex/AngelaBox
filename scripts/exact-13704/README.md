# Unchanged APK 13704 controlled emulator fixtures

These fixtures are exclusively synthetic and are not an installable AngelaBox release.
The target must retain SHA-256 `9a071caec85f288276e2d6777d6cfa91146aec59101d2ea61ecf73e58931fb74`, version 13704, package `io.chainbox.app.isolated`. No target APK bytes are modified and nothing is rebuilt as a substitute for the target.

The small helper APK and matching Java sources provide an isolated HTTPS probe and a read-only synthetic ContentProvider. Its exported provider serves only the committed controlled test config, not personal files.

`probe-https/key.pem` is a deliberately public, disposable test TLS key paired with the probe's pinned test certificate. It is not a user credential and must never be used for a real service. The SOCKS peer refuses every host/port except `probe.wabi.invalid`/`10.123.45.67`:18443. All test services bind only host loopback; the emulator uses its host-loopback alias 10.0.2.2.

Acceptance requires observed ordinary content-URI import, OS VPN consent, TUN/network state, HTTPS failure before, a matching 200 and peer receipt during VPN, tunnel removal and HTTPS failure after stop. Translation tests do not establish native ARM64 or real-device acceptance.

The native software-emulation guest uses the image console to request the same timeout multiplier as its low-performance mode, without requesting low-RAM mode (which correlated with an unsupported-freeform SystemUI crash). The console/property receipts and actual UI evidence determine whether this hypothesis works; these settings alone are not acceptance. The disposable guest skips the image setup wizard through Android provisioning settings; target app state, import and VPN consent remain ordinary UI actions.

The dashboard exposes both a card service toggle and a bottom-right service FAB.
The controlled validator selects the observed lower FAB only when exactly two
non-overlapping service controls belong to the target Dashboard; all other
ambiguities still fail closed. This changes the fixture, never target app behavior.
The disposable TLS certificate was refreshed on 2026-12-06 (valid until
2027-01-05); both helper source and helper APK carry that test certificate.
`build_probe.sh` rebuilds only the synthetic helper with a disposable signing key.


The disposable guest has a root-only, single-destination (10.0.2.2/32) policy
route to keep TCP ADB's control connection outside the VPN; this is a test-only
environment change, not production behavior. The separate non-root probe app and
its 10.123.45.67 target are not exempted. The CI captures rules, table, probe UID,
VPN state, both-side HTTPS evidence and stop state; it makes no pass claim without
all original checks. This route's actual effectiveness still requires device evidence.
