package com.ciber.trade.feature.markets

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.domain.usecase.MarketFilter
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.testing.FakeMarkets
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.MainDispatcherRule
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
class MarketsViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val markets = FakeMarkets()
    private val settings = InMemorySettings(AppSettings(watchlist = Watchlist(listOf(SampleData.eur.id))))

    private fun test(body: suspend TestScope.(MarketsViewModel) -> Unit) = runScreenTest({ MarketsViewModel(markets, settings, TestClock()) }, { it.state }, body)

    private fun MarketsViewModel.names() = state.value.markets.valueOrNull.orEmpty().map { it.row.instrument.name }

    @Test fun `search works with and without the slash`() =
        test { model ->
            model.search("ethusdt")
            runCurrent()
            assertEquals(listOf("ETH/USDT"), model.names())
        }

    @Test fun `filters by group and by watchlist`() =
        test { model ->
            model.choose(MarketFilter.Only(AssetClass.CRYPTO))
            runCurrent()
            assertTrue(model.state.value.markets.valueOrNull!!.all { it.row.instrument.assetClass == AssetClass.CRYPTO })
            model.choose(MarketFilter.Watched)
            runCurrent()
            assertEquals(listOf("EUR/USD"), model.names())
        }

    @Test fun `nothing found is an empty state, not an error`() =
        test { model ->
            model.search("no such market")
            runCurrent()
            assertEquals(DataState.Empty, model.state.value.markets)
        }

    @Test fun `a failure without data can be retried`() =
        test { model ->
            markets.rows.value = DataState.Failure(FailureReason.SERVER)
            runCurrent()
            assertEquals(DataState.Failure(FailureReason.SERVER, null), model.state.value.markets)
            model.retry()
            runCurrent()
            assertEquals(1, markets.refreshes)
        }
}
