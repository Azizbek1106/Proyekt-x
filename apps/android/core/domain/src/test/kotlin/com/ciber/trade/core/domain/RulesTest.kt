package com.ciber.trade.core.domain

import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.AutopilotMode
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.Estimate
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketInstrument
import com.ciber.trade.core.domain.model.MarketQuote
import com.ciber.trade.core.domain.model.MarketStatus
import com.ciber.trade.core.domain.model.Money
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.model.TradeSide
import com.ciber.trade.core.domain.model.TradingSignal
import com.ciber.trade.core.domain.model.Verdict
import com.ciber.trade.core.domain.rule.AutopilotRule
import com.ciber.trade.core.domain.rule.Freshness
import com.ciber.trade.core.domain.rule.LiveRequirement
import com.ciber.trade.core.domain.rule.ModeChange
import com.ciber.trade.core.domain.rule.PositionSizer
import com.ciber.trade.core.domain.rule.QuoteState
import com.ciber.trade.core.domain.rule.SizeResult
import com.ciber.trade.core.domain.rule.VerdictRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.math.BigDecimal
import java.time.Duration
import java.time.Instant

class RulesTest {
    private val now = Instant.parse("2026-12-23T05:24:00Z")
    private val eth =
        MarketInstrument(InstrumentId("ETHUSDT"), "ETH/USDT", "Ethereum", "ETH", AssetClass.CRYPTO, "USD", 2, BigDecimal("0.001"), BigDecimal("0.001"))

    private fun quote(
        age: Duration = Duration.ZERO,
        kind: SourceKind = SourceKind.LIVE,
        status: MarketStatus = MarketStatus.OPEN,
        delayed: Boolean = false,
    ) = MarketQuote(eth.id, BigDecimal("3312.30"), BigDecimal("3312.50"), BigDecimal("3312.40"), BigDecimal("3284.16"), DataSource("x", kind), now - age, now, status, delayed)

    // Verdict

    @Test fun `a narrow band on one side gives that side`() {
        assertEquals(Verdict.BUY, VerdictRule.verdict(Estimate(0.83, 0.10)))
        assertEquals(Verdict.SELL, VerdictRule.verdict(Estimate(0.17, 0.10)))
    }

    @Test fun `a band that reaches the middle means wait, whatever the best estimate`() {
        assertEquals(Verdict.WAIT, VerdictRule.verdict(Estimate(0.90, 0.30)))
        assertEquals(Verdict.WAIT, VerdictRule.verdict(Estimate(0.10, 0.30)))
        assertEquals(Verdict.WAIT, VerdictRule.verdict(Estimate(0.50, 0.0)))
    }

    @Test fun `full uncertainty never gives a side`() {
        for (step in 0..100) assertEquals(Verdict.WAIT, VerdictRule.verdict(Estimate(step / 100.0, 1.0)))
    }

    // Freshness

    @Test fun `only a fresh price from a real source is live`() {
        assertEquals(QuoteState.Live, Freshness.stateOf(quote(Duration.ofSeconds(10)), AssetClass.CRYPTO, now))
        assertEquals(QuoteState.Stale(Duration.ofSeconds(11)), Freshness.stateOf(quote(Duration.ofSeconds(11)), AssetClass.CRYPTO, now))
        assertEquals(QuoteState.Live, Freshness.stateOf(quote(Duration.ofSeconds(11)), AssetClass.FOREX, now))
        assertEquals(QuoteState.Stale(Duration.ofSeconds(31)), Freshness.stateOf(quote(Duration.ofSeconds(31)), AssetClass.FOREX, now))
    }

    @Test fun `nothing but live allows trading`() {
        val states =
            listOf(
                Freshness.stateOf(null, AssetClass.CRYPTO, now),
                Freshness.stateOf(quote(kind = SourceKind.SAMPLE), AssetClass.CRYPTO, now),
                Freshness.stateOf(quote(kind = SourceKind.SIMULATED), AssetClass.CRYPTO, now),
                Freshness.stateOf(quote(delayed = true), AssetClass.STOCK, now),
                Freshness.stateOf(quote(status = MarketStatus.CLOSED), AssetClass.STOCK, now),
                Freshness.stateOf(quote(Duration.ofMinutes(5)), AssetClass.CRYPTO, now),
            )
        assertEquals(listOf(QuoteState.Unavailable, QuoteState.Sample, QuoteState.Simulated, QuoteState.Delayed, QuoteState.MarketClosed), states.dropLast(1))
        assertTrue(states.none { it.allowsTrading })
        assertTrue(QuoteState.Live.allowsTrading)
    }

    @Test fun `a price from the future is not trusted`() {
        assertEquals(QuoteState.Stale(null), Freshness.stateOf(quote(Duration.ofMinutes(-2)), AssetClass.CRYPTO, now))
        assertEquals(QuoteState.Live, Freshness.stateOf(quote(Duration.ofSeconds(-3)), AssetClass.CRYPTO, now))
    }

    // Position size

    private fun size(
        equity: String = "10248.60",
        risk: String = "0.5",
        side: TradeSide = TradeSide.BUY,
        entry: String = "3312.40",
        stop: String = "3268.00",
    ) = PositionSizer.size(Money.of(equity, "USD"), BigDecimal(risk), side, BigDecimal(entry), BigDecimal(stop), eth)

    @Test fun `size matches the calculator screen`() {
        val sized = size() as SizeResult.Sized
        assertEquals(0, sized.volume.compareTo(BigDecimal("1.154")))
        assertEquals(Money.of("51.24", "USD"), sized.moneyAtRisk.rounded())
    }

    @Test fun `rounding down never risks more than accepted`() {
        for (cents in 1..400) {
            val stop = BigDecimal("3312.40") - BigDecimal(cents).movePointLeft(1)
            val sized = size(stop = stop.toPlainString()) as SizeResult.Sized
            assertTrue(sized.moneyAtRisk <= Money.of("51.243", "USD"))
        }
    }

    @Test fun `wrong input is refused with a reason`() {
        assertEquals(SizeResult.Refused(SizeResult.Reason.STOP_AT_ENTRY), size(stop = "3312.40"))
        assertEquals(SizeResult.Refused(SizeResult.Reason.STOP_ON_WRONG_SIDE), size(stop = "3400"))
        assertEquals(SizeResult.Refused(SizeResult.Reason.STOP_ON_WRONG_SIDE), size(side = TradeSide.SELL))
        assertEquals(SizeResult.Refused(SizeResult.Reason.RISK_ABOVE_LIMIT), size(risk = "2.01"))
        assertEquals(SizeResult.Refused(SizeResult.Reason.RISK_ABOVE_LIMIT), size(risk = "0"))
        assertEquals(SizeResult.Refused(SizeResult.Reason.NO_EQUITY), size(equity = "0"))
        assertEquals(SizeResult.Refused(SizeResult.Reason.BELOW_MINIMUM_VOLUME), size(equity = "51", risk = "0.05"))
    }

    @Test fun `a small account risks a tenth of a percent at most`() {
        val sized = size(equity = "49", risk = "1", entry = "100", stop = "90") as SizeResult.Sized
        assertEquals(0, sized.usedRiskPercent.compareTo(BigDecimal("0.1")))
    }

    // Autopilot

    @Test fun `live is blocked even when every requirement is met`() {
        for (from in AutopilotMode.entries) {
            val change = AutopilotRule.change(from, AutopilotMode.LIVE, LiveRequirement.entries.toSet())
            assertEquals(ModeChange.Blocked(emptySet(), unavailableInThisVersion = true), change)
        }
    }

    @Test fun `stepping down is always allowed, paper needs approval`() {
        for (from in AutopilotMode.entries) assertEquals(ModeChange.Allowed, AutopilotRule.change(from, AutopilotMode.OFF, emptySet()))
        assertEquals(ModeChange.NeedsApproval, AutopilotRule.change(AutopilotMode.SIGNAL_ONLY, AutopilotMode.PAPER, emptySet()))
        assertEquals(ModeChange.Allowed, AutopilotRule.change(AutopilotMode.OFF, AutopilotMode.ASSISTED, emptySet()))
    }

    // Signals

    @Test fun `a signal without a proper stop cannot exist`() {
        fun signal(stop: String, target: String) =
            TradingSignal("s", eth.id, TradeSide.BUY, BigDecimal("3312.40"), BigDecimal(stop), BigDecimal(target), now, now.plusSeconds(60), "trend")
        assertThrows(IllegalArgumentException::class.java) { signal("3400", "3500") }
        assertThrows(IllegalArgumentException::class.java) { signal("3268", "3300") }
        val good = signal("3268.00", "3401.20")
        assertEquals(0, good.rewardToRisk.compareTo(BigDecimal("2.00")))
        assertFalse(good.isExpired(now))
        assertTrue(good.isExpired(now.plusSeconds(60)))
    }
}
