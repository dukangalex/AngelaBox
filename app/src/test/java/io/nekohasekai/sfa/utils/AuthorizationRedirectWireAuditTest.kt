package io.nekohasekai.sfa.utils

import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.Assert.*
import org.junit.Test
import java.io.IOException
import java.net.*
import java.util.Collections
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import javax.net.ssl.HttpsURLConnection

/** Host JVM, trusted test CA, controlled loopback CONNECT proxy; no Android VPN. */
class AuthorizationRedirectWireAuditTest {
    @Test fun sameOriginKeepsAuthorizationCrossPortDropsIt() = verifyRedirects("Authorization")

    @Test fun lowercaseAuthorizationIsAlsoRemoved() = verifyRedirects("authorization")

    private fun verifyRedirects(headerName: String) {
        val host = "wabi-redirect-origin.invalid"
        val cert = HeldCertificate.Builder().addSubjectAlternativeName(host).build()
        val serverTls = HandshakeCertificates.Builder().heldCertificate(cert).build()
        val clientTls = HandshakeCertificates.Builder().addTrustedCertificate(cert.certificate).build()
        val oldTunnel = TunnelGate.up
        val oldProxy = ProxySelector.getDefault()
        val oldFactory = HttpsURLConnection.getDefaultSSLSocketFactory()
        val executor = Executors.newCachedThreadPool()
        try {
            MockWebServer().use { first ->
                MockWebServer().use { second ->
                    first.useHttps(serverTls.sslSocketFactory(), false)
                    second.useHttps(serverTls.sslSocketFactory(), false)
                    first.start(InetAddress.getLoopbackAddress(), 0)
                    second.start(InetAddress.getLoopbackAddress(), 0)
                    first.enqueue(MockResponse().setResponseCode(302).addHeader("Location", "/same"))
                    first.enqueue(MockResponse().setResponseCode(302).addHeader("Location", "https://$host:${second.port}/other"))
                    second.enqueue(MockResponse().setResponseCode(302).addHeader("Location", "https://$host:${first.port}/return"))
                    first.enqueue(MockResponse().setResponseCode(200).setBody("ok"))
                    ServerSocket(0, 3, InetAddress.getLoopbackAddress()).use { proxy ->
                        proxy.soTimeout = 30_000
                        val targets = Collections.synchronizedList(mutableListOf<String>())
                        val listener = executor.submit {
                            while (!proxy.isClosed) {
                                val incoming = try {
                                    proxy.accept()
                                } catch (e: SocketException) {
                                    if (proxy.isClosed) break else throw e
                                }
                                executor.submit {
                                    incoming.use {
                                        it.soTimeout = 30_000
                                        val input = it.getInputStream()
                                        val buf = StringBuilder()
                                        while (!buf.endsWith("\r\n\r\n") && buf.length < 8192) {
                                            val ch = input.read()
                                            if (ch < 0) throw IOException("short CONNECT")
                                            buf.append(ch.toChar())
                                        }
                                        val target = buf.toString().lineSequence().first().split(' ')[1]
                                        val port = target.substringAfterLast(':').toInt()
                                        require(target == "$host:$port" && (port == first.port || port == second.port))
                                        targets.add(target)
                                        Socket(InetAddress.getLoopbackAddress(), port).use { upstream ->
                                            it.getOutputStream().write("HTTP/1.1 200 Connection Established\r\n\r\n".toByteArray())
                                            it.getOutputStream().flush()
                                            val upload = executor.submit {
                                                try {
                                                    input.copyTo(upstream.getOutputStream())
                                                } catch (_: IOException) {}
                                            }
                                            try {
                                                upstream.getInputStream().copyTo(it.getOutputStream())
                                            } catch (_: IOException) {}
                                            upload.cancel(true)
                                        }
                                    }
                                }
                            }
                        }
                        ProxySelector.setDefault(object : ProxySelector() {
                            override fun select(uri: URI?) = listOf(Proxy(Proxy.Type.HTTP, InetSocketAddress(InetAddress.getLoopbackAddress(), proxy.localPort)))
                            override fun connectFailed(uri: URI?, sa: SocketAddress?, ioe: IOException?) {}
                        })
                        HttpsURLConnection.setDefaultSSLSocketFactory(clientTls.sslSocketFactory())
                        TunnelGate.setUp(true)
                        val result = HTTPClient().use { client ->
                            client.getString("https://$host:${first.port}/start", RemoteUrlGuard.Kind.SUBSCRIPTION, mapOf(headerName to "Bearer fixture-only"))
                        }
                        assertEquals("ok", result)
                        val a = first.takeRequest(10, TimeUnit.SECONDS)!!
                        val b = first.takeRequest(10, TimeUnit.SECONDS)!!
                        val c = second.takeRequest(10, TimeUnit.SECONDS)!!
                        assertEquals("Bearer fixture-only", a.getHeader("Authorization"))
                        assertEquals("Bearer fixture-only", b.getHeader("Authorization"))
                        assertNull(c.getHeader("Authorization"))
                        val d = first.takeRequest(10, TimeUnit.SECONDS)!!
                        assertNull(d.getHeader("Authorization"))
                        // A keep-alive proxy tunnel may serve both same-origin requests;
                        // count destinations, not one CONNECT per HTTP request.
                        proxy.close()
                        listener.get(10, TimeUnit.SECONDS)
                        assertTrue(targets.contains("$host:${first.port}"))
                        assertTrue(targets.contains("$host:${second.port}"))
                    }
                }
            }
        } finally {
            TunnelGate.setUp(oldTunnel)
            HttpsURLConnection.setDefaultSSLSocketFactory(oldFactory)
            ProxySelector.setDefault(oldProxy)
            executor.shutdownNow()
        }
    }
}
