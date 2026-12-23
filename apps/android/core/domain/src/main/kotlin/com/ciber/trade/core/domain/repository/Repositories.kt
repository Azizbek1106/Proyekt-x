package com.ciber.trade.core.domain.repository

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.Timeframe
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/**
 * Where the screens get their data. Each flow starts with [DataState.Loading] and goes on for as long as somebody
 * collects it. [refresh] asks again after a failure. There is deliberately no way to place an order here.
 */
interface MarketRepository {
    val rows: Flow<DataState<List<MarketRow>>>

    fun candles(
        instrument: InstrumentId,
        timeframe: Timeframe,
    ): Flow<DataState<List<MarketCandle>>>

    suspend fun refresh()
}

interface PortfolioRepository {
    val portfolio: Flow<DataState<Portfolio>>

    suspend fun refresh()
}

interface AnalysisRepository {
    /** The instruments the analysis covers. */
    val covered: List<InstrumentId>

    fun latest(instrument: InstrumentId): Flow<DataState<AnalysisReport>>

    suspend fun refresh()
}

interface SettingsRepository {
    val settings: Flow<AppSettings>

    suspend fun update(change: (AppSettings) -> AppSettings)
}

fun interface Clock {
    fun now(): Instant
}
