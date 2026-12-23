package com.ciber.trade

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.model.Watchlist
import com.ciber.trade.core.domain.repository.ServerCheck
import com.ciber.trade.core.domain.repository.ServerGateway
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.testing.FakeAnalysis
import com.ciber.trade.core.testing.FakeMarkets
import com.ciber.trade.core.testing.FakePortfolio
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.NOW
import com.ciber.trade.core.testing.TestClock

val SERVER = ServerAddress.orNull("https://my.server")!!

class FakeServices(
    settings: AppSettings = AppSettings(watchlist = Watchlist(listOf(SampleData.eth.id, SampleData.eur.id, SampleData.gold.id))),
) : AppServices {
    override val clock = TestClock()
    override val settings = InMemorySettings(settings)
    override val markets =
        FakeMarkets().apply { candles.value = mapOf(Timeframe.H1 to DataState.Content(SampleData.candles(SampleData.eth.id, Timeframe.H1, NOW))) }
    var answer: ServerCheck = ServerCheck.Failed(FailureReason.OFFLINE)
    override val gateway = ServerGateway { answer }
    override val portfolio = FakePortfolio()
    override val analysis = FakeAnalysis()

    /** What the app holds once a server on its simulator is in use: its prices, and nothing made up beside them. */
    fun connect() {
        val simulator = DataSource("Simulator", SourceKind.SIMULATED)
        answer = ServerCheck.Reachable(simulator)
        settings.settings.value = settings.settings.value.copy(server = SERVER)
        markets.rows.value = DataState.Content(SampleData.rows(NOW).map { row -> row.copy(quote = row.quote?.copy(source = simulator)) })
        portfolio.portfolio.value = DataState.Empty
        analysis.reports.value = emptyMap()
    }
}
