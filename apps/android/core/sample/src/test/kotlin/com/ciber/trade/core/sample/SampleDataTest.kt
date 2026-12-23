package com.ciber.trade.core.sample

import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.Money
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.model.Verdict
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.domain.rule.Freshness
import com.ciber.trade.core.domain.rule.PortfolioMath
import com.ciber.trade.core.domain.rule.QuoteState
import com.ciber.trade.core.domain.usecase.MarketBreadth
import com.ciber.trade.core.domain.usecase.MarketFilter
import com.ciber.trade.core.domain.usecase.findMarkets
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.math.BigDecimal
import java.time.Instant

class SampleDataTest {
    private val now = Instant.parse("2026-12-23T05:24:00Z")
    private val rows = SampleData.rows(now)

    private fun usd(amount: String) = Money.of(amount, "USD")

    @Test fun `no sample price can pass for a real one`() {
        for (row in rows) assertEquals(QuoteState.Sample, Freshness.stateOf(row.quote, row.instrument.assetClass, now))
    }

    @Test fun `the portfolio adds up`() {
        val portfolio = SampleData.portfolio(now)
        assertEquals(listOf("14.61", "19", "-3.8").map(::usd), portfolio.positions.map { it.result })
        assertEquals(usd("29.81"), portfolio.openResult)
        assertEquals(usd("10248.60"), portfolio.equity)
        assertEquals(usd("62.40"), portfolio.dayResult)
        assertEquals(usd("47.60"), portfolio.openRisk)
    }

    @Test fun `one missing price makes the total unknown`() {
        val portfolio = SampleData.portfolio(now)
        val broken = portfolio.copy(positions = portfolio.positions.mapIndexed { i, p -> if (i == 1) p.copy(currentPrice = null) else p })
        assertNull(broken.openResult)
        assertNull(broken.equity)
        assertNull(broken.dayResult)
        assertEquals(usd("47.60"), broken.openRisk)
    }

    @Test fun `progress runs from the stop to the target for both sides`() {
        val (btc, eur, gold) = SampleData.portfolio(now).positions
        assertEquals(BigDecimal("0.5698"), PortfolioMath.progress(btc, btc.currentPrice!!))
        assertEquals(BigDecimal("0.5867"), PortfolioMath.progress(eur, eur.currentPrice!!))
        assertEquals(0, PortfolioMath.progress(gold, BigDecimal("1"))!!.signum())
        assertNull(PortfolioMath.progress(gold.copy(takeProfit = null), BigDecimal("2650")))
    }

    @Test fun `candles are possible, in order and end at the last price`() {
        for (row in rows) for (timeframe in Timeframe.entries) {
            val candles = SampleData.candles(row.instrument.id, timeframe, now)
            assertEquals(48, candles.size)
            assertEquals(0, candles.last().close.compareTo(row.quote!!.last))
            assertTrue(candles.zipWithNext().all { (a, b) -> b.openTime.epochSecond - a.openTime.epochSecond == timeframe.seconds && a.close == b.open })
            assertTrue(candles.last().openTime <= now)
        }
        assertTrue(SampleData.candles(InstrumentId("NOPE"), Timeframe.H1, now).isEmpty())
    }

    @Test fun `the same data comes out every time`() {
        assertEquals(rows, SampleData.rows(now))
        assertEquals(SampleData.candles(SampleData.eth.id, Timeframe.H1, now), SampleData.candles(SampleData.eth.id, Timeframe.H1, now))
    }

    @Test fun `reports show both a side and a wait, in every language`() {
        assertEquals(Verdict.BUY, SampleData.report(SampleData.eth.id, now)!!.verdict)
        assertEquals(Verdict.WAIT, SampleData.report(SampleData.btc.id, now)!!.verdict)
        for (id in SampleData.covered) {
            val report = SampleData.report(id, now)!!
            assertTrue(report.evidence.any { it.supports } && report.evidence.any { !it.supports })
            for (language in AppLanguage.entries) {
                val texts = listOf(report.summary, report.invalidation) + report.evidence.flatMap { listOf(it.claim, it.detail) }
                assertTrue(texts.all { it[language].isNotBlank() })
            }
        }
    }

    @Test fun `search ignores case and signs, filters combine with it`() {
        fun names(query: String, filter: MarketFilter = MarketFilter.All, watch: Watchlist = Watchlist(emptyList())) = findMarkets(rows, query, filter, watch).map { it.instrument.name }
        assertEquals(listOf("ETH/USDT"), names("eth"))
        assertEquals(listOf("ETH/USDT"), names("Eth/Usdt"))
        assertEquals(listOf("XAU/USD"), names("gold"))
        assertEquals(emptyList<String>(), names("eth", MarketFilter.Only(AssetClass.FOREX)))
        assertEquals(listOf("EUR/USD", "GBP/USD"), names("", MarketFilter.Only(AssetClass.FOREX)))
        assertEquals(listOf("BTC/USDT"), names("", MarketFilter.Watched, Watchlist(listOf(SampleData.btc.id))))
        assertEquals(rows.size, names("  ").size)
    }

    @Test fun `breadth leaves out markets with no known change`() {
        val all = MarketBreadth.of(rows)
        assertEquals(rows.size, all.total)
        assertEquals(1, all.unchanged)
        val unknown = rows.map { it.copy(quote = it.quote?.copy(previousClose = null)) }
        assertEquals(0, MarketBreadth.of(unknown).total)
    }

    @Test fun `repositories answer with content, unknown markets are empty`() =
        runBlocking {
            assertTrue(SampleMarketRepository { now }.rows.first() is DataState.Content)
            assertEquals(DataState.Empty, SampleMarketRepository { now }.candles(InstrumentId("NOPE"), Timeframe.H1).first())
            assertEquals(DataState.Empty, SampleAnalysisRepository { now }.latest(SampleData.eur.id).first())
        }
}
