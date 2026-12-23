package com.ciber.trade

import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.testing.FakeAnalysis
import com.ciber.trade.core.testing.FakeMarkets
import com.ciber.trade.core.testing.FakePortfolio
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.NOW
import com.ciber.trade.core.testing.TestClock
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.domain.model.Timeframe

class FakeServices(
    settings: AppSettings = AppSettings(watchlist = Watchlist(listOf(SampleData.eth.id, SampleData.eur.id, SampleData.gold.id))),
) : AppServices {
    override val clock = TestClock()
    override val settings = InMemorySettings(settings)
    override val markets =
        FakeMarkets().apply { candles.value = mapOf(Timeframe.H1 to DataState.Content(SampleData.candles(SampleData.eth.id, Timeframe.H1, NOW))) }
    override val portfolio = FakePortfolio()
    override val analysis = FakeAnalysis()
}
