package io.nekohasekai.sfa.utils

import org.junit.Assert.*
import org.junit.Test
import java.util.concurrent.CancellationException

class ConfigGateProductionAdapterTest {
    private val content = "{\"dns\":{\"servers\":[{\"tag\":\"dns\",\"address\":\"local\"}]},\"outbounds\":[{\"type\":\"direct\",\"tag\":\"direct\"}]}"

    @Test fun actualProductionEntryRejectsUnavailableAndroidJNIOnHost() {
        assertTrue(ConfigGate.validate(content) is ConfigGate.Result.Rejected)
    }

    @Test fun nativeNullAndExceptionsRejectWithoutRetryOrDetails() {
        val calls = listOf<(String) -> ConfigGate.KernelCheckResult?>(
            { null },
            { throw IllegalStateException("private fixture text") },
            { throw UnsatisfiedLinkError("private fixture text") },
            { throw NoSuchMethodError("private fixture text") },
        )
        calls.forEach { native ->
            var count = 0
            val result = ConfigGate.validateProduction(content) {
                count++
                native(it)
            }
            assertTrue(result is ConfigGate.Result.Rejected)
            assertEquals(1, count)
            assertFalse((result as ConfigGate.Result.Rejected).reason.contains("private fixture text"))
        }
    }

    @Test fun productionRejectsIncompatibleAndInconsistentStatusWithoutHeal() {
        listOf(
            ConfigGate.KernelCheckResult(2, "ok", ""),
            ConfigGate.KernelCheckResult(1, "unknown", "untrusted"),
            ConfigGate.KernelCheckResult(1, "ok", "untrusted"),
            ConfigGate.KernelCheckResult(1, "config_invalid", ""),
            ConfigGate.KernelCheckResult(1, "tls_client_pin_mode", ""),
        ).forEach { status ->
            var count = 0
            assertTrue(
                ConfigGate.validateProduction(content) {
                    count++
                    status
                } is ConfigGate.Result.Rejected,
            )
            assertEquals(1, count)
        }
    }

    @Test fun productionPolicyRejectsBeforeHealAndAcceptsConsistentSuccess() {
        listOf("tls_client_pin_mode", "tls_client_pin_ca_conflict", "tls_reality_client_auth").forEach { code ->
            var count = 0
            assertTrue(
                ConfigGate.validateProduction(content) {
                    count++
                    ConfigGate.KernelCheckResult(1, code, "fixture")
                } is ConfigGate.Result.Rejected,
            )
            assertEquals(1, count)
        }
        assertEquals(ConfigGate.Result.Accepted(false), ConfigGate.validateProduction(content) { ConfigGate.KernelCheckResult(1, "ok", "") })
    }

    @Test fun startupOracleAcceptsOnlyConsistentTypedSuccess() {
        assertNull(ConfigGate.oracleError(ConfigGate.KernelCheckResult(1, "ok", "")))
        listOf(
            ConfigGate.KernelCheckResult(1, "config_invalid", "decode error"),
            ConfigGate.KernelCheckResult(1, "tls_client_pin_mode", "fixture"),
            ConfigGate.KernelCheckResult(1, "tls_client_pin_ca_conflict", "fixture"),
            ConfigGate.KernelCheckResult(1, "tls_reality_client_auth", "fixture"),
            ConfigGate.KernelCheckResult(1, "some_future_code", "fixture"),
            ConfigGate.KernelCheckResult(0, "native_unavailable", "native status unavailable"),
            ConfigGate.KernelCheckResult(2, "ok", ""),
            ConfigGate.KernelCheckResult(1, "ok", "untrusted"),
            ConfigGate.KernelCheckResult(1, "config_invalid", ""),
        ).forEach { status ->
            val error = ConfigGate.oracleError(status)
            assertNotNull(error)
            assertTrue(error!!.isNotEmpty())
        }
        assertEquals(
            "decode error",
            ConfigGate.oracleError(ConfigGate.KernelCheckResult(1, "config_invalid", "decode error")),
        )
    }

    @Test fun cancellationPropagatesInsteadOfBeingReportedAsInvalidConfig() {
        val expected = CancellationException("cancelled")
        try {
            ConfigGate.validateProduction(content) { throw expected }
            fail("cancellation swallowed")
        } catch (actual: CancellationException) {
            assertSame(expected, actual)
        }
    }

    @Test fun nativeFailureAfterHealAlsoRejects() {
        var count = 0
        val result = ConfigGate.validateProduction(content) {
            count++
            if (count == 1) ConfigGate.KernelCheckResult(1, "config_invalid", "legacy dns") else null
        }
        assertTrue(result is ConfigGate.Result.Rejected)
        assertEquals(2, count)
    }
}
