package io.nekohasekai.sfa.utils

import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Regression coverage for exception propagation through config overrides.
 * Exercises only baseline public/internal APIs; no production test seams
 * are used. A failing script must keep its cause, and chain
 * failures must preserve both the message and the underlying cause.
 */
class ConfigOverridePropagationTest {

    @Test
    fun applyAllPreservesScriptCauseAndChangesNothing() {
        val root = JSONObject().put(
            "outbounds",
            JSONArray().put(JSONObject().put("type", "direct").put("tag", "direct")),
        )
        val before = root.toString()
        val bad = OverlayScript(
            id = "propagation-bad",
            name = "propagationbad",
            enabled = true,
            source = OverlayScripts.SOURCE_CODE,
            code = "function main(c) { throw new Error('boom-propagation'); }",
        )
        val thrown = try {
            runBlocking { ConfigScriptOverride.applyAll(root, listOf(bad), "{}") }
            null
        } catch (e: IllegalStateException) {
            e
        }
        assertTrue("failing script must abort applyAll", thrown != null)
        assertTrue(thrown!!.message.orEmpty().contains("propagationbad"))
        assertNotNull("patched applyAll must preserve the script failure as cause", thrown.cause)
        var chain = ""
        var cur: Throwable? = thrown
        while (cur != null) {
            chain += (cur.message ?: "") + " | "
            cur = cur.cause
        }
        assertTrue("cause chain must contain the script error text: $chain", chain.contains("boom-propagation"))
        assertEquals(before, root.toString())
    }

    @Test
    fun chainApplyExceptionCarriesCauseAndKeepsMessage() {
        val rootCause = IllegalArgumentException("root-cause")
        val e = ChainApplyException("chain failed propagation", rootCause)
        assertEquals("chain failed propagation", e.message)
        assertEquals("root-cause", e.cause?.message)
    }

    @Test
    fun chainApplyExceptionSingleArgStillWorks() {
        val e = ChainApplyException("only message")
        assertEquals("only message", e.message)
        assertNull(e.cause)
    }
}
