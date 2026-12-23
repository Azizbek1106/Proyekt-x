package com.ciber.trade.core.domain

import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.ServerAddress.Parsed
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ServerAddressTest {
    private fun origin(text: String) = (ServerAddress.parse(text) as Parsed.Valid).address.origin

    @Test fun `takes what people type`() {
        assertEquals("https://1-2-3-4.sslip.io", origin(" 1-2-3-4.sslip.io "))
        assertEquals("https://my.server", origin("https://My.Server/api/v1?x=1"))
        assertEquals("https://my.server:8443", origin("my.server:8443/"))
        assertEquals("http://127.0.0.1:8000", origin("http://127.0.0.1:8000"))
    }

    @Test fun `an address without protection is refused with its own reason`() {
        assertEquals(Parsed.NotSecure, ServerAddress.parse("http://my.server"))
        assertEquals(Parsed.NotSecure, ServerAddress.parse("http://192.168.1.5:8000"))
        assertEquals(Parsed.NotSecure, ServerAddress.parse("http://localhost.evil.com"))
    }

    @Test fun `anything else is not an address`() {
        for (text in listOf("", "  ", "my server", "https://", "ftp://my.server", "https://user:secret@my.server", "javascript:alert(1)", "https://my.server:99999", "https://-bad-.com", "https://my_server")) {
            assertEquals(text, Parsed.NotAnAddress, ServerAddress.parse(text))
        }
        assertNull(ServerAddress.orNull(null))
    }
}
