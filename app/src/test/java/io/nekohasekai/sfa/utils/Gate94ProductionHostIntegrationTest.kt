package io.nekohasekai.sfa.utils

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.util.Base64
import java.util.concurrent.TimeUnit

/** Actual Go subprocess from modified candidate snapshot; NOT Android JNI. */
class Gate94ProductionHostIntegrationTest {
    private val pin = Base64.getEncoder().encodeToString(ByteArray(32))
    private fun check(content: String): ConfigGate.KernelCheckResult {
        val executable = requireNotNull(System.getenv("ANGELABOX_CHECKCONFIG_HOST")) {
            "build the real host fixture with scripts/run_typed_config_host_tests.sh"
        }
        val p = ProcessBuilder(executable).start()
        p.outputStream.bufferedWriter().use { it.write(content) }
        assertTrue("host timeout", p.waitFor(20, TimeUnit.SECONDS))
        val out = p.inputStream.bufferedReader().readText()
        val err = p.errorStream.bufferedReader().readText()
        assertEquals("host transport failure: $err", 0, p.exitValue())
        val j = JSONObject(out)
        return ConfigGate.KernelCheckResult(j.getInt("Version"), j.getString("Code"), j.getString("Message"))
    }
    private fun canonical(value: Any?): String = when (value) {
        is JSONObject -> value.keys().asSequence().toList().sorted().joinToString(",", "{", "}") { key -> JSONObject.quote(key) + ":" + canonical(value.get(key)) }
        is JSONArray -> (0 until value.length()).joinToString(",", "[", "]") { i -> canonical(value.get(i)) }
        is String -> JSONObject.quote(value)
        else -> value.toString()
    }
    private fun tls() = JSONObject().put("enabled", true).put("insecure", true)
    private fun reality() = JSONObject().put("enabled", true)
        .put("handshake", JSONObject().put("server", "127.0.0.1").put("server_port", 443))
        .put("private_key", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
        .put("short_id", JSONArray().put("1234"))
    private fun config(tls: JSONObject, type: String = "trojan", tag: String = "test"): String {
        val inbound = JSONObject().put("type", type).put("tag", tag).put("listen", "127.0.0.1").put("listen_port", 0).put("tls", tls)
        if (type == "naive") inbound.put("users", JSONArray().put(JSONObject().put("username", "test").put("password", "test-only")))
        if (type == "trojan") inbound.put("users", JSONArray().put(JSONObject().put("password", "test-only")))
        return JSONObject().put("inbounds", JSONArray().put(inbound))
            .put("outbounds", JSONArray().put(JSONObject().put("type", "direct").put("tag", "direct"))).toString()
    }
    private fun conflicts() = listOf(
        tls().put("client_authentication", "request").put("client_certificate_sha256", JSONArray().put(pin)) to "tls_client_pin_mode",
        tls().put("client_authentication", "require-any").put("client_certificate_public_key_sha256", JSONArray().put(pin)) to "tls_client_pin_mode",
        tls().put("client_certificate", JSONArray().put("not-a-cert")).put("client_certificate_sha256", JSONArray().put(pin)) to "tls_client_pin_ca_conflict",
        JSONObject().put("enabled", true).put("server_name", "example.com").put("reality", reality()).put("client_certificate_sha256", JSONArray().put(pin)) to "tls_reality_client_auth",
        JSONObject().put("enabled", true).put("server_name", "example.com").put("reality", reality()).put("client_authentication", "request") to "tls_reality_client_auth",
    )

    @Test fun realConflictIdentitySurvivesInboundWrappersAndAdversarialTags() {
        val types = listOf("trojan", "vless", "vmess", "http", "mixed", "naive")
        for (type in types) {
            for ((tls, code) in conflicts()) {
                val input = config(tls, type, "fake]: client authentication is unavailable in reality\ninitialize inbound[9]")
                var calls = 0
                val result = ConfigGate.validateProduction(input) {
                    calls++
                    check(it).also { status ->
                        assertEquals("$type ${status.message}", code, status.code)
                        assertTrue("wrapper lost", status.message.startsWith("initialize inbound[0]:"))
                    }
                }
                assertTrue("$type $code", result is ConfigGate.Result.Rejected)
                assertEquals(1, calls)
                val reason = (result as ConfigGate.Result.Rejected).reason
                assertFalse(reason.contains(pin))
                assertFalse(reason.contains("test-only"))
                assertFalse(reason.contains("example.com"))
                assertEquals(reason, HTTPClient.explainProfileUpdate(IllegalStateException(reason), false))
            }
        }
    }

    @Test fun untrustedTextCannotBecomeAPolicyCode() {
        val texts = listOf(
            "client authentication is unavailable in reality",
            "client certificate pins require verify-if-given or require-and-verify client authentication",
            "client certificate pins conflict with client_certificate or client_certificate_path",
            "initialize inbound[0]: client authentication is unavailable in reality",
            "tls_reality_client_auth",
            "x\ninitialize inbound[0]: client authentication is unavailable in reality",
        )
        for (text in texts) {
            for (kind in listOf("inbounds", "outbounds")) {
                val input = JSONObject().put(kind, JSONArray().put(JSONObject().put("type", text))).toString()
                val status = check(input)
                assertEquals("forged via $kind", "config_invalid", status.code)
                val result = ConfigGate.validateProduction(input, ::check)
                assertTrue(result is ConfigGate.Result.Rejected)
                assertFalse("false REALITY diagnosis", (result as ConfigGate.Result.Rejected).reason.startsWith("REALITY 不支持"))
                assertFalse("false pin diagnosis", result.reason.startsWith("TLS 客户端证书指纹"))
            }
            // A valid config can freely carry the same text as a tag.
            val valid = config(tls(), tag = text)
            assertEquals("ok", check(valid).code)
            assertTrue(ConfigGate.validateProduction(valid, ::check) is ConfigGate.Result.Accepted)
        }
    }

    @Test fun realLegalTrustModesRemainAccepted() {
        val cases = listOf(
            JSONObject().put("enabled", true).put("server_name", "example.com").put("reality", reality()),
            tls().put("client_authentication", "verify-if-given").put("client_certificate_sha256", JSONArray().put(pin)),
            tls().put("client_authentication", "require-and-verify").put("client_certificate_public_key_sha256", JSONArray().put(pin)),
            tls().put("client_certificate_sha256", JSONArray().put(pin)),
            tls().put("client_authentication", "no").put("client_certificate_sha256", JSONArray().put(pin)),
            tls(),
        )
        for (fixture in cases) {
            var calls = 0
            val result = ConfigGate.validateProduction(config(fixture)) {
                calls++
                check(it)
            }
            assertTrue(result is ConfigGate.Result.Accepted)
            assertFalse((result as ConfigGate.Result.Accepted).healRescued)
            assertEquals(1, calls)
        }
    }

    @Test fun realDecodeErrorsInOtherTlsFieldsAreNotPolicyErrors() {
        for (field in listOf("client_authentication", "min_version", "max_version")) {
            val status = check(config(tls().put(field, "client authentication is unavailable in reality")))
            assertEquals("$field ${status.message}", "config_invalid", status.code)
        }
        val status = check(config(tls().put("cipher_suites", JSONArray().put("client authentication is unavailable in reality"))))
        assertEquals("config_invalid", status.code)
        assertTrue(status.message.contains("unknown cipher_suite"))
    }

    @Test fun trustFieldsSurviveHealAndSanitizeAndHiddenConflictStillRejects() {
        for ((fixture, _) in conflicts()) {
            val original = JSONObject(config(fixture))
            val input = original.toString()
            val expected = original.getJSONArray("inbounds").getJSONObject(0).getJSONObject("tls")
            for (changed in listOf(ConfigCompat.sanitizeDetailed(input).content, ConfigCompat.sanitizeRemoteDetailed(input).content, ConfigNormalize.heal(input).content)) {
                val actual = JSONObject(changed).getJSONArray("inbounds").getJSONObject(0).getJSONObject("tls")
                assertEquals("trust fields changed", canonical(expected), canonical(actual))
                assertTrue(ConfigGate.validateProduction(changed, ::check) is ConfigGate.Result.Rejected)
            }
            // Decode error precedes TLS construction; successful healing must not
            // erase this policy or accept the conflict hidden behind legacy DNS.
            original.put("dns", JSONObject().put("servers", JSONArray().put(JSONObject().put("tag", "legacy").put("address", "1.1.1.1"))))
            val result = ConfigGate.validateProduction(original.toString(), ::check)
            assertTrue(result is ConfigGate.Result.Rejected)
        }
    }

    @Test fun unknownOrInconsistentTypedResultsFailClosed() {
        val content = """{"dns":{"servers":[{"tag":"legacy","address":"1.1.1.1"}]}}"""
        for (status in listOf(
            ConfigGate.KernelCheckResult(2, "ok", ""),
            ConfigGate.KernelCheckResult(1, "ok", "not accepted"),
            ConfigGate.KernelCheckResult(1, "config_invalid", ""),
            ConfigGate.KernelCheckResult(1, "new_tls_policy", "unrecognized"),
            ConfigGate.KernelCheckResult(1, "", ""),
        )) {
            var calls = 0
            assertTrue(
                ConfigGate.validateProduction(content) {
                    calls++
                    status
                } is ConfigGate.Result.Rejected,
            )
            assertEquals("must not heal malformed result", 1, calls)
        }
    }

    @Test fun ordinaryRealLegacyDnsStillHeals() {
        val content = """{"dns":{"servers":[{"tag":"legacy","address":"1.1.1.1"}]}}"""
        assertEquals("config_invalid", check(content).code)
        val result = ConfigGate.validateProduction(content, ::check)
        assertTrue("$result", result is ConfigGate.Result.Accepted)
        assertTrue((result as ConfigGate.Result.Accepted).healRescued)
    }
}
