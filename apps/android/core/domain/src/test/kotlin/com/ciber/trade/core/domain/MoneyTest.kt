package com.ciber.trade.core.domain

import com.ciber.trade.core.domain.model.Money
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.math.BigDecimal

class MoneyTest {
    private fun usd(amount: String) = Money.of(amount, "USD")

    @Test fun `adding many small amounts stays exact`() {
        var sum = Money.zero("USD")
        repeat(1_000) { sum += usd("0.10") }
        assertEquals(usd("100"), sum)
    }

    @Test fun `trailing zeros do not make amounts different`() {
        assertEquals(usd("5"), usd("5.000"))
        assertEquals(usd("5").hashCode(), usd("5.000").hashCode())
        assertEquals("100 USD", usd("1E+2").toString())
        assertNotEquals(usd("5"), Money.of("5", "EUR"))
    }

    @Test fun `different currencies never mix`() {
        assertThrows(IllegalArgumentException::class.java) { usd("1") + Money.of("1", "EUR") }
        assertThrows(IllegalArgumentException::class.java) { usd("1") > Money.of("1", "EUR") }
        assertThrows(IllegalArgumentException::class.java) { Money.of("1", "usd") }
    }

    @Test fun `percent of nothing is unknown, not zero`() {
        assertNull(usd("5").percentOf(usd("0")))
        assertEquals(0, usd("5").percentOf(usd("200"))!!.compareTo(BigDecimal("2.5")))
    }

    @Test fun `rounding happens only when asked`() {
        val third = usd("10") * BigDecimal("0.3333333")
        assertEquals("3.333333 USD", third.toString())
        assertEquals(usd("3.33"), third.rounded())
        assertTrue((-third).isNegative)
        assertFalse(third.isNegative)
    }

    /** Guards the rule itself: nobody may bring floating-point numbers into the accounting types later. */
    @Test fun `accounting types contain no Double or Float`() {
        val source = "src/main/kotlin/com/ciber/trade/core/domain"
        val dir = listOf(File(source), File("core/domain/$source")).first { it.isDirectory }
        val accounting = listOf("model/Money.kt", "model/Market.kt", "model/Trading.kt", "model/Strategy.kt", "rule/PortfolioMath.kt", "rule/PositionSizer.kt")
        for (name in accounting) {
            val code = File(dir, name).readLines().filterNot { it.trimStart().startsWith("*") || it.trimStart().startsWith("/") }
            assertFalse("$name uses a floating-point type", code.any { Regex("\\b(Double|Float|toDouble|toFloat)\\b").containsMatchIn(it) })
        }
    }
}
