package com.ciber.trade.core.sample

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.PortfolioRepository
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf

/** Stands where the server will be. Answers at once and never pretends to load. */
class SampleMarketRepository(
    private val clock: Clock,
) : MarketRepository {
    override val rows: Flow<DataState<List<MarketRow>>> = flow { emit(DataState.Content(SampleData.rows(clock.now()))) }

    override fun candles(
        instrument: InstrumentId,
        timeframe: Timeframe,
    ): Flow<DataState<List<MarketCandle>>> =
        flow {
            val candles = SampleData.candles(instrument, timeframe, clock.now())
            emit(if (candles.isEmpty()) DataState.Empty else DataState.Content(candles))
        }

    override suspend fun refresh() = Unit
}

class SamplePortfolioRepository(
    private val clock: Clock,
) : PortfolioRepository {
    override val portfolio: Flow<DataState<Portfolio>> = flow { emit(DataState.Content(SampleData.portfolio(clock.now()))) }

    override suspend fun refresh() = Unit
}

class SampleAnalysisRepository(
    private val clock: Clock,
) : AnalysisRepository {
    override val covered: List<InstrumentId> = SampleData.covered

    override fun latest(instrument: InstrumentId): Flow<DataState<AnalysisReport>> =
        flowOf(SampleData.report(instrument, clock.now())?.let { DataState.Content(it) } ?: DataState.Empty)

    override suspend fun refresh() = Unit
}
