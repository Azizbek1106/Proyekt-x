package com.ciber.trade.core.data

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.PortfolioRepository
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart

// Sample data until the user names a server. From then on nothing on the screens is a sample any more: a made-up portfolio
// beside real prices would look like a real one. What the server cannot give yet is empty, and the screen says why.

@OptIn(ExperimentalCoroutinesApi::class)
class SourcedMarkets(
    server: Flow<ServerAddress?>,
    private val sample: MarketRepository,
    private val connect: (ServerAddress) -> MarketRepository,
) : MarketRepository {
    private var connected: Pair<ServerAddress, MarketRepository>? = null
    private val chosen = server.distinctUntilChanged().map(::repositoryFor)

    override val rows: Flow<DataState<List<MarketRow>>> = chosen.flatMapLatest { it.rows.onStart { emit(DataState.Loading) } }

    override fun candles(
        instrument: InstrumentId,
        timeframe: Timeframe,
    ): Flow<DataState<List<MarketCandle>>> = chosen.flatMapLatest { it.candles(instrument, timeframe).onStart { emit(DataState.Loading) } }

    override suspend fun refresh() = chosen.first().refresh()

    /** One repository for each address, so that all screens share its questions to the server. */
    @Synchronized
    private fun repositoryFor(address: ServerAddress?): MarketRepository {
        if (address == null) return sample
        connected?.let { (known, repository) -> if (known == address) return repository }
        return connect(address).also { connected = address to it }
    }
}

@OptIn(ExperimentalCoroutinesApi::class)
class SourcedPortfolio(
    server: Flow<ServerAddress?>,
    private val sample: PortfolioRepository,
) : PortfolioRepository {
    override val portfolio: Flow<DataState<Portfolio>> =
        server.distinctUntilChanged().flatMapLatest { if (it == null) sample.portfolio else flowOf(DataState.Empty) }

    override suspend fun refresh() = sample.refresh()
}

@OptIn(ExperimentalCoroutinesApi::class)
class SourcedAnalysis(
    private val server: Flow<ServerAddress?>,
    private val sample: AnalysisRepository,
) : AnalysisRepository {
    override val covered: List<InstrumentId> = sample.covered

    override fun latest(instrument: InstrumentId): Flow<DataState<AnalysisReport>> =
        server.distinctUntilChanged().flatMapLatest { if (it == null) sample.latest(instrument) else flowOf(DataState.Empty) }

    override suspend fun refresh() = sample.refresh()
}
