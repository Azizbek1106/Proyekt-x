package com.ciber.trade.core.testing

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.PortfolioRepository
import com.ciber.trade.core.domain.repository.SettingsRepository
import com.ciber.trade.core.sample.SampleData
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import java.time.Instant

val NOW: Instant = Instant.parse("2026-12-23T09:14:00Z")

/** A clock the test moves by hand. */
class TestClock(
    var time: Instant = NOW,
) : Clock {
    override fun now(): Instant = time
}

class FakeMarkets(
    first: DataState<List<MarketRow>> = DataState.Content(SampleData.rows(NOW)),
) : MarketRepository {
    override val rows = MutableStateFlow(first)
    val candles = MutableStateFlow<Map<Timeframe, DataState<List<MarketCandle>>>>(emptyMap())
    var refreshes = 0

    override fun candles(
        instrument: InstrumentId,
        timeframe: Timeframe,
    ): Flow<DataState<List<MarketCandle>>> = candles.map { it[timeframe] ?: DataState.Loading }

    override suspend fun refresh() {
        refreshes++
    }
}

class FakePortfolio(
    first: DataState<Portfolio> = DataState.Content(SampleData.portfolio(NOW)),
) : PortfolioRepository {
    override val portfolio = MutableStateFlow(first)
    var refreshes = 0

    override suspend fun refresh() {
        refreshes++
    }
}

class FakeAnalysis : AnalysisRepository {
    override val covered: List<InstrumentId> = SampleData.covered
    val reports = MutableStateFlow(covered.associateWith { id -> report(id) })
    var refreshes = 0

    override fun latest(instrument: InstrumentId): Flow<DataState<AnalysisReport>> = reports.map { it[instrument] ?: DataState.Empty }

    override suspend fun refresh() {
        refreshes++
    }

    private fun report(id: InstrumentId): DataState<AnalysisReport> = SampleData.report(id, NOW)?.let { DataState.Content(it) } ?: DataState.Empty
}

class InMemorySettings(
    first: AppSettings = AppSettings(),
) : SettingsRepository {
    override val settings = MutableStateFlow(first)

    override suspend fun update(change: (AppSettings) -> AppSettings) = settings.update(change)
}
