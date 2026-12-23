package com.ciber.trade.core.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.math.BigDecimal

class ValueFormatTest {
    private val uz = ValueFormat(AppLanguage.UZBEK)
    private val en = ValueFormat(AppLanguage.ENGLISH)

    private fun String.d() = BigDecimal(this)

    @Test fun `each language groups and separates its own way`() {
        assertEquals("10\u00A0248,60", uz.number("10248.6".d(), 2))
        assertEquals("10,248.60", en.number("10248.6".d(), 2))
        assertEquals("1,08420", uz.number("1.0842".d(), 5))
        assertEquals("1,234,567", en.number("1234567".d(), 0))
    }

    @Test fun `the sign stands before the currency`() {
        assertEquals("+\$62,40", uz.money("62.4".d(), "USD", signed = true))
        assertEquals("\u2212\$3.80", en.money("-3.8".d(), "USD", signed = true))
        assertEquals("\$0.00", en.money("0".d(), "USD", signed = true))
        assertEquals("12.00\u00A0UZS", en.money("12".d(), "UZS"))
    }

    @Test fun `a value that rounds to zero has no sign`() {
        assertEquals("0,00%", uz.percent("-0.001".d()))
        assertEquals("\$0.00", en.money("0.004".d(), "USD", signed = true))
    }

    @Test fun `percent always shows its direction`() {
        assertEquals("+0,61%", uz.percent("0.6126".d()))
        assertEquals("\u22120.18%", en.percent("-0.18".d()))
        assertEquals("0.46%", en.percent("0.4644".d(), signed = false))
    }

    @Test fun `language tags from Android are understood`() {
        assertEquals(AppLanguage.UZBEK, AppLanguage.fromTag("uz-Latn-UZ"))
        assertEquals(AppLanguage.RUSSIAN, AppLanguage.fromTag("ru_RU"))
        assertNull(AppLanguage.fromTag("fr"))
        assertNull(AppLanguage.fromTag(null))
    }
}
