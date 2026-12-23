package com.ciber.trade.feature.markets

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.testing.FakeAnalysis
import com.ciber.trade.core.testing.FakeMarkets
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.MainDispatcherRule
import com.ciber.trade.core.testing.NOW
import com.ciber.trade.core.testing.TestClock
import com.ciber.trade.core.testing.runScreenTest
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class AssetViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val markets = FakeMarkets()
    private val settings = InMemorySettings()

    private fun test(
        id: InstrumentId = SampleData.eth.id,
        body: suspend TestScope.(AssetViewModel) -> Unit,
    ) = runScreenTest({ AssetViewModel(id, markets, FakeAnalysis(), settings, TestClock()) }, { it.state }, body)

    /** While the 4-hour candles are on their way, the chart must not show the 1-hour ones under a "4h" label. */
    @Test fun `changing the timeframe never mixes candles and label`() =
        test { model ->
            val hour = DataState.Content(SampleData.candles(SampleData.eth.id, Timeframe.H1, NOW))
            markets.candles.value = mapOf(Timeframe.H1 to hour)
            runCurrent()
            assertEquals(Timeframe.H1 to hour, model.state.value.let { it.timeframe to it.candles })
            model.show(Timeframe.H4)
            runCurrent()
            assertEquals(Timeframe.H4 to DataState.Loading, model.state.value.let { it.timeframe to it.candles })
        }

    @Test fun `the star adds and removes the market`() =
        test { model ->
            model.toggleWatched()
            runCurrent()
            assertTrue(model.state.value.isWatched)
            model.toggleWatched()
            runCurrent()
            assertEquals(emptyList<InstrumentId>(), settings.settings.value.watchlist.instruments)
        }

    @Test fun `an unknown market is an empty state`() =
        test(InstrumentId("NOPE")) { model ->
            assertEquals(DataState.Empty, model.state.value.market)
        }

    @Test fun `a market without analysis shows none`() =
        test(SampleData.gold.id) { model ->
            val state = model.state.value
            assertEquals(DataState.Empty, state.report)
            assertEquals("XAU/USD", state.market.valueOrNull!!.row.instrument.name)
        }
}
