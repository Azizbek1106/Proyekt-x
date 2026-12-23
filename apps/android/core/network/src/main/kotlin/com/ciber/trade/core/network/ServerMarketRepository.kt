package com.ciber.trade.core.network

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import kotlinx.coroutines.channels.BufferOverflow
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.shareIn
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Prices and candles from the user's own server. Asks every few seconds, and only while a screen is open. All screens
 * share one row of questions. A price is only called live when the server itself says that its prices are real.
 */
class ServerMarketRepository(
    private val api: MarketApi,
    private val clock: Clock,
    scope: CoroutineScope,
) : MarketRepository {
    private val again = MutableSharedFlow<Unit>(extraBufferCapacity = 1, onBufferOverflow = BufferOverflow.DROP_OLDEST)

    override val rows: Flow<DataState<List<MarketRow>>> =
        poll(PRICES_MILLIS, ::loadRows).shareIn(scope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS, 0), replay = 1)

    override fun candles(
        instrument: InstrumentId,
        timeframe: Timeframe,
    ): Flow<DataState<List<MarketCandle>>> =
        poll(CANDLES_MILLIS) {
            when (val answer = api.candles(instrument.value, timeframe.code, CANDLE_COUNT)) {
                is ApiResult.Success -> ApiResult.Success(answer.value.toDomain())
                is ApiResult.Failure -> answer
            }
        }

    override suspend fun refresh() {
        again.emit(Unit)
    }

    private suspend fun loadRows(): ApiResult<List<MarketRow>> =
        coroutineScope {
            val source = async { api.source() }
            val instruments = api.instruments()
            when (val origin = source.await()) {
                is ApiResult.Failure -> origin
                is ApiResult.Success ->
                    when (instruments) {
                        is ApiResult.Failure -> instruments
                        is ApiResult.Success -> ApiResult.Success(instruments.value.toRows(origin.value))
                    }
            }
        }

    private fun List<InstrumentDto>.toRows(origin: MarketSourceDto): List<MarketRow> {
        val source = origin.toDomain()
        val now = clock.now()
        return mapNotNull { dto -> dto.toDomain()?.let { MarketRow(it, dto.ticker?.toDomain(it, source, now)) } }
    }

    /** Asks, waits, asks again. After failures it waits longer each time; [refresh] ends the wait at once. */
    private fun <T> poll(
        everyMillis: Long,
        load: suspend () -> ApiResult<List<T>>,
    ): Flow<DataState<List<T>>> =
        flow {
            var last: DataState<List<T>> = DataState.Loading
            var failures = 0
            while (true) {
                val answer = load()
                last =
                    when (answer) {
                        is ApiResult.Success -> if (answer.value.isEmpty()) DataState.Empty else DataState.Content(answer.value)
                        is ApiResult.Failure -> DataState.Failure(answer.reason, last.valueOrNull)
                    }
                failures = if (answer is ApiResult.Failure) failures + 1 else 0
                emit(last)
                withTimeoutOrNull(everyMillis shl failures.coerceAtMost(MAX_DOUBLINGS)) { again.first() }
            }
        }

    private companion object {
        /** Well inside the 10 seconds after which a crypto price counts as stale. */
        const val PRICES_MILLIS = 3_000L
        const val CANDLES_MILLIS = 10_000L
        const val CANDLE_COUNT = 120
        const val KEEP_ALIVE_MILLIS = 5_000L

        /** 3 s, 6 s, 12 s, then every 24 s */
        const val MAX_DOUBLINGS = 3
    }
}
