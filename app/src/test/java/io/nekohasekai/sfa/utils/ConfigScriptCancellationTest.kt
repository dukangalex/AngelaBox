package io.nekohasekai.sfa.utils

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.util.concurrent.atomic.AtomicBoolean

class ConfigScriptCancellationTest {
    private fun script(id: String, name: String, code: String) = OverlayScript(
        id = id,
        name = name,
        enabled = true,
        source = OverlayScripts.SOURCE_CODE,
        code = code,
    )
    private val endlessCode = "function main(c) { while (true) {} return c; }"
    private val okCode = "function main(c) { c.added = true; return c; }"

    @Test
    fun coroutineCancellationInterruptsEndlessScriptPromptly() = runBlocking {
        val root = JSONObject("{\"original\":true}")
        val first = script("gate55_first", "gate55first", okCode)
        val endless = script("gate55_long", "gate55long", endlessCode)
        val flagAtExit = AtomicBoolean(true)
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
        val job = scope.async {
            try {
                ConfigScriptOverride.applyAll(root, listOf(first, endless), "{}")
            } finally {
                flagAtExit.set(Thread.currentThread().isInterrupted)
            }
        }
        delay(400)
        val c0 = System.nanoTime()
        job.cancel()
        val outcome = try {
            job.await()
            "completed"
        } catch (e: Throwable) {
            "${e.javaClass.name}:${e.message}"
        }
        val afterMs = (System.nanoTime() - c0) / 1_000_000
        println("GATE55_NATURAL_CANCEL outcome=$outcome afterMs=$afterMs interrupt=$flagAtExit")
        scope.cancel()
        assertTrue("prompt interrupt after=${afterMs}ms outcome=$outcome", afterMs < 1000)
        assertTrue("expected CancellationException, got $outcome", outcome.contains("CancellationException"))
        assertFalse("caller interrupt flag must be clean", flagAtExit.get())
        assertTrue(root.getBoolean("original"))
        assertFalse("first script output must not commit on cancel", root.has("added"))
        val okRoot = JSONObject("{\"original\":true}")
        ConfigScriptOverride.applyAll(okRoot, listOf(script("gate55_ok", "gate55ok", okCode)), "{}")
        assertTrue("subsequent script must succeed after cancel", okRoot.getBoolean("added"))
        val direct = JSONObject(ConfigScriptOverride.ScriptEngine.run(okCode, "{\"original\":true}", "gate55direct", "{}"))
        assertTrue(direct.getBoolean("added"))
    }

    @Test
    fun ordinaryScriptFailureStaysOrdinaryFailure() = runBlocking {
        val root = JSONObject("{\"original\":true}")
        val bad = script(
            "gate55_bad",
            "gate55bad",
            "function main(c) { c.added = true; throw new Error('ordinary-gate55'); }",
        )
        try {
            ConfigScriptOverride.applyAll(root, listOf(bad), "{}")
            fail("expected ordinary script failure")
        } catch (e: CancellationException) {
            fail("ordinary failure must not become cancellation: $e")
        } catch (e: IllegalStateException) {
            assertTrue(e.message.orEmpty().contains("gate55bad"))
            var chainText = ""
            var cur: Throwable? = e
            while (cur != null) {
                chainText += cur.message.orEmpty()
                cur = cur.cause
            }
            assertTrue("cause chain must carry ordinary text: $chainText", chainText.contains("ordinary-gate55"))
        }
        assertTrue(root.getBoolean("original"))
        assertFalse(root.has("added"))
    }

    @Test
    fun ordinaryTimeoutStaysOrdinaryFailure() = runBlocking {
        val root = JSONObject("{\"original\":true}")
        val endless = script("gate55_slow", "gate55slow", endlessCode)
        val started = System.nanoTime()
        try {
            ConfigScriptOverride.applyAll(root, listOf(endless), "{}")
            fail("expected ordinary timeout")
        } catch (e: CancellationException) {
            fail("uncancelled timeout must not become cancellation: $e")
        } catch (e: IllegalStateException) {
            var chain = ""
            var cur: Throwable? = e
            while (cur != null) {
                chain += cur.message.orEmpty()
                cur = cur.cause
            }
            assertTrue("timeout attribution missing: $chain", chain.contains("超时"))
        }
        val tookMs = (System.nanoTime() - started) / 1_000_000
        println("GATE55_ORDINARY_TIMEOUT tookMs=$tookMs")
        assertTrue("timeout should take about 5s, took ${tookMs}ms", tookMs >= 4000 && tookMs < 9000)
        assertTrue(root.getBoolean("original"))
    }
}
