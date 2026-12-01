# Unchanged APK 13704 controlled emulator fixtures

These fixtures are exclusively synthetic and are not an installable AngelaBox release.
The target must retain SHA-256 `9a071caec85f288276e2d6777d6cfa91146aec59101d2ea61ecf73e58931fb74`, version 13704, package `io.chainbox.app.isolated`. No target APK bytes are modified and nothing is rebuilt as a substitute for the target.

The small helper APK and matching Java sources provide an isolated HTTPS probe and a read-only synthetic ContentProvider. Its exported provider serves only the committed controlled test config, not personal files.

`probe-https/key.pem` is a deliberately public, disposable test TLS key paired with the probe's pinned test certificate. It is not a user credential and must never be used for a real service. The SOCKS peer refuses every host/port except `probe.wabi.invalid`/`10.123.45.67`:18443. All test services bind only host loopback; the emulator uses its host-loopback alias 10.0.2.2.

Acceptance requires observed ordinary content-URI import, OS VPN consent, TUN/network state, HTTPS failure before, a matching 200 and peer receipt during VPN, tunnel removal and HTTPS failure after stop. Translation tests do not establish native ARM64 or real-device acceptance.
