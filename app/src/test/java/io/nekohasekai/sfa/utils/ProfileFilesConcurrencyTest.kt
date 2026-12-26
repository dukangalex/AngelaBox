package io.nekohasekai.sfa.utils

import java.io.File
import java.nio.file.Files
import java.util.concurrent.ConcurrentLinkedQueue
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ProfileFilesConcurrencyTest {
    @Test
    fun concurrentWritersNeverShareTemporaryFilesOrExposePartialContent() {
        val dir = Files.createTempDirectory("profile-files-test").toFile()
        val target = File(dir, "profile.json")
        val payloads = (0 until 8).map { n -> "writer-$n:" + n.toString().repeat(65536) }
        val failures = ConcurrentLinkedQueue<Throwable>()
        val running = AtomicBoolean(true)
        val start = CountDownLatch(1)
        val pool = Executors.newFixedThreadPool(payloads.size + 1)
        try {
            ProfileFiles.writeAtomically(target, payloads[0])
            val reader = pool.submit {
                start.await()
                while (running.get()) {
                    try {
                        check(target.readText() in payloads) { "partial or mixed content visible" }
                    } catch (e: Throwable) {
                        failures.add(e)
                        break
                    }
                }
            }
            val writers = payloads.map { payload ->
                pool.submit {
                    start.await()
                    repeat(12) {
                        try {
                            ProfileFiles.writeAtomically(target, payload)
                        } catch (e: Throwable) {
                            failures.add(e)
                        }
                    }
                }
            }
            start.countDown()
            writers.forEach { it.get(60, TimeUnit.SECONDS) }
            running.set(false)
            reader.get(60, TimeUnit.SECONDS)
            assertTrue("concurrent writes failed: $failures", failures.isEmpty())
            assertTrue("final content must be one complete candidate", target.readText() in payloads)
            assertEquals(listOf("profile.json"), dir.listFiles()!!.map { it.name })
        } finally {
            running.set(false)
            pool.shutdownNow()
            dir.deleteRecursively()
        }
    }
}
