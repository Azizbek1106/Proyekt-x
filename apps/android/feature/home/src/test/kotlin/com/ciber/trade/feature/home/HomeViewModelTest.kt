package com.ciber.trade.feature.home

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.domain.rule.QuoteState
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.testing.FakeAnalysis
import com.ciber.trade.core.testing.FakeMarkets
import com.ciber.trade.core.testing.FakePortfolio
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.MainDispatcherRule
import com.ciber.trade.core.testing.NOW
import com.ciber.trade.core.testing.TestClock
import com.ciber.trade.core.testing.runScreenTest
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class HomeViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val markets = FakeMarkets()
    private val portfolio = FakePortfolio()
    private val analysis = FakeAnalysis()
    private val settings = InMemorySettings(AppSettings(watchlist = Watchlist(listOf(SampleData.gold.id, SampleData.eth.id))))
    private val clock = TestClock()

    private fun test(body: suspend TestScope.(HomeViewModel) -> Unit) =
        runScreenTest({ HomeViewModel(markets, portfolio, analysis, settings, clock) }, { it.state }, body)

    @Test fun `sample data is marked as sample`() =
        test { model ->
            val state = model.state.value
            assertEquals(SourceKind.SAMPLE, state.origin)
            assertTrue(state.watchlist.valueOrNull!!.all { it.state is QuoteState.Sample })
        }

    @Test fun `the watchlist keeps the order of the user`() =
        test { model ->
            val shown = model.state.value.watchlist.valueOrNull!!
            assertEquals(listOf("XAU/USD", "ETH/USDT"), shown.map { it.row.instrument.name })
        }

    @Test fun `an empty watchlist is an empty state`() =
        test { model ->
            settings.settings.value = AppSettings()
            runCurrent()
            assertEquals(DataState.Empty, model.state.value.watchlist)
        }

    @Test fun `a lost connection keeps the last numbers and says so`() =
        test { model ->
            val known = portfolio.portfolio.value.valueOrNull!!
            portfolio.portfolio.value = DataState.Failure(FailureReason.OFFLINE, known)
            runCurrent()
            assertEquals(DataState.Failure(FailureReason.OFFLINE, known), model.state.value.portfolio)
        }

    @Test fun `trying again asks all three sources`() =
        test { model ->
            model.retry()
            runCurrent()
            assertEquals(listOf(1, 1, 1), listOf(markets.refreshes, portfolio.refreshes, analysis.refreshes))
        }

    @Test fun `hiding the balance is remembered`() =
        test { model ->
            assertFalse(model.state.value.hideBalance)
            model.toggleBalance()
            runCurrent()
            assertTrue(model.state.value.hideBalance)
            assertTrue(settings.settings.value.hideBalance)
        }

    /** A live price that stops arriving must stop looking live, without any message from the server. */
    @Test fun `a live price turns stale by itself`() =
        test { model ->
            val live = DataSource("Binance", SourceKind.LIVE)
            markets.rows.value = DataState.Content(SampleData.rows(NOW).map { it.copy(quote = it.quote!!.copy(source = live, sourceTime = NOW, receivedAt = NOW)) })
            runCurrent()

            fun eth() = model.state.value.watchlist.valueOrNull!!.single { it.row.instrument.id == SampleData.eth.id }.state
            assertEquals(QuoteState.Live, eth())
            clock.time = NOW.plusSeconds(11)
            advanceTimeBy(1_001)
            assertTrue(eth() is QuoteState.Stale)
            assertFalse(eth().allowsTrading)
        }
}
