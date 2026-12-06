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


## Controlled recovery increment

After the baseline window, the peer uses a local fixture-only flag to reject
SOCKS CONNECT with failure. The independent app must report HTTPS failure while
TUN is still present and its UID route remains through TUN. Removing that flag
must allow a new HTTPS request with a matching peer receipt without a manual
VPN restart. This is a synthetic server-side refusal, not a physical network
switch or a general fail-closed/leak test.

The fixture then stops via the target UI, confirms TUN removal and synthetic
DNS failure, starts the same imported profile again via UI, observes another
independent HTTPS success through TUN, and normally stops again. Unknown UI
prompts block the fixture. The target APK, configuration, system permission
handling and destination allowlist are unchanged. The separate helper/peer
is test apparatus, not new product functionality.

Host-only tests cover receipt rejection, route/interface assertions, and a real
loopback SOCKS/TLS success-refusal-recovery roundtrip. These tests do not establish
the target Android APK's recovery behavior; CI's original device/peer evidence
is required. A failed extended run does not erase the separately preserved
baseline run 47614075312.

IPv6 fixture: only a single synthetic IPv6 TCP destination fd00:1234:5678::68:18444 routed from an independent Android UID via the configured IPv6 TUN address. The SOCKS peer receives the IPv6 address over its IPv4 transport and generates a fixed test echo locally; no external IPv6 connection is made. Require IPv6 UID route via tun0, actual TUN IPv6 address, probe marker and peer receipt. Host-only checks and helper build do not prove Android functionality, general IPv6, UDP or leak protection.

IPv6 follow-up explicitly disables the visible 禁用 IPv6 switch only inside a disposable test guest. Initial checked state and subsequent unchecked state must be evidenced. Uses documentation destination 2001:db8::68 via verified TUN route before sending; no claim about default IPv6 availability or leak protection.

IPv6 baseline comparison: two disposable ARM64 guest runs (`default`, `toggle_off`) use a separate UID and one host IPv6 TCP listener reached through QEMU SLIRP at fec0::2:18445. Before, during and after VPN each saves route, app marker, network state and host-side receipt. Before and after must both succeed to establish the test is meaningful; during may succeed or fail and is reported as observed. This fixture does not establish general IPv6, physical network behavior or broad leak protection. Target APK is unchanged.
