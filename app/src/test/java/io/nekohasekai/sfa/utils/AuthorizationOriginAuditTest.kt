package io.nekohasekai.sfa.utils

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AuthorizationOriginAuditTest {
    @Test fun crossPortIsNotSameOrigin() {
        assertFalse(HTTPClient.sameHost("https://api.github.com/releases", "https://api.github.com:8443/releases"))
        assertFalse(HTTPClient.sameHost("https://example.com:9443/a", "https://example.com:9444/b"))
    }

    @Test fun defaultPortAndCaseAreSameOrigin() {
        assertTrue(HTTPClient.sameHost("https://API.GITHUB.COM/a", "https://api.github.com:443/b"))
    }

    @Test fun crossSchemeIsNotSameOrigin() {
        assertFalse(HTTPClient.sameHost("https://example.com/a", "http://example.com/b"))
    }

    @Test fun sameNonDefaultPortIsSameOrigin() {
        assertTrue(HTTPClient.sameHost("https://example.com:8443/a", "HTTPS://EXAMPLE.COM:8443/b"))
        assertFalse(HTTPClient.sameHost("https://example.com:8443/a", "https://example.com/b"))
    }

    @Test fun rejectsInvalidOrigins() {
        val valid = "https://example.com/a"
        for (url in listOf("https://user@example.com/a", "https://example.com:0/a", "https://example.com:65536/a", "https://example.com:/a", "https:///a", "not a url", "http://example.com/a")) {
            assertFalse(url, HTTPClient.sameHost(valid, url))
            assertFalse(url, HTTPClient.sameHost(url, valid))
        }
    }
}
