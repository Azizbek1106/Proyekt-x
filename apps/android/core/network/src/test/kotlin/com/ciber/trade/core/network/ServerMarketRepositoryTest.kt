package com.ciber.trade.core.network

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.rule.QuoteState
import com.ciber.trade.core.domain.usecase.quotedAt
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
import java.math.BigDecimal
import java.time.Instant

@OptIn(ExperimentalCoroutinesApi::class)
class ServerMarketRepositoryTest {
    private val now = Instant.ofEpochSecond(1_800_000_000)

    private class FakeApi : MarketApi {
        var source: ApiResult<MarketSourceDto> = ApiResult.Success(MarketSourceDto("binance", simulated = false, connected = true, fresh = true))
        var instruments: ApiResult<List<InstrumentDto>> = ApiResult.Success(emptyList())
        var questions = 0

        override suspend fun source() = source

        override suspend fun instruments() = instruments.also { questions++ }

        override suspend fun candles(
            symbol: String,
            timeframe: String,
            limit: Int,
        ): ApiResult<CandlesDto> = ApiResult.Failure(FailureReason.UNKNOWN, "unknown_symbol")
    }

    private val api = FakeApi()

    private fun String.d() = BigDecimal(this)

    private val btc =
        InstrumentDto("BTCUSDT", "crypto", "BTC", "USDT", 2, "1".d(), "0.00001".d(), "0.00001".d(), TickerDto("94210.49".d(), "94210.51".d(), "94210.50".d(), "1.24".d(), now.epochSecond))

    /** Runs [body] with a screen open on the prices; [seen] is everything it was shown. */
    private fun test(body: suspend TestScope.(repository: ServerMarketRepository, seen: List<DataState<List<MarketRow>>>) -> Unit) =
        runTest {
            val scope = CoroutineScope(StandardTestDispatcher(testScheduler))
            val repository = ServerMarketRepository(api, { now }, scope)
            val seen = mutableListOf<DataState<List<MarketRow>>>()
            val screen = launch { repository.rows.collect { seen += it } }
            runCurrent()
            body(repository, seen)
            screen.cancel()
            scope.cancel()
        }

    @Test fun `real prices are live, simulated ones never are`() {
        api.instruments = ApiResult.Success(listOf(btc))
        test { _, seen ->
            assertEquals(QuoteState.Live, seen.last().valueOrNull!!.quotedAt(now).single().state)
            api.source = ApiResult.Success(MarketSourceDto("simulator", simulated = true, connected = true, fresh = true))
            advanceTimeBy(3_001)
            assertEquals(QuoteState.Simulated, seen.last().valueOrNull!!.quotedAt(now).single().state)
        }
    }

    /** An older server cannot say where its prices come from. Then the app shows none rather than guess. */
    @Test fun `without a known origin there are no prices`() {
        api.instruments = ApiResult.Success(listOf(btc))
        api.source = ApiResult.Failure(FailureReason.UNKNOWN)
        test { _, seen -> assertEquals(listOf(DataState.Failure<List<MarketRow>>(FailureReason.UNKNOWN)), seen) }
    }

    @Test fun `a lost connection keeps the last prices and asks less and less often`() {
        api.instruments = ApiResult.Success(listOf(btc))
        test { repository, seen ->
            val known = seen.last().valueOrNull
            api.instruments = ApiResult.Failure(FailureReason.OFFLINE)
            advanceTimeBy(3_001)
            assertEquals(DataState.Failure(FailureReason.OFFLINE, known), seen.last())
            assertEquals(2, api.questions)
            advanceTimeBy(5_000)
            assertEquals(2, api.questions)
            advanceTimeBy(1_001)
            assertEquals(3, api.questions)
            repository.refresh()
            runCurrent()
            assertEquals(4, api.questions)
        }
    }

    @Test fun `two screens ask once, and nobody asks when none is open`() {
        api.instruments = ApiResult.Success(listOf(btc))
        test { repository, _ ->
            val second = launch { repository.rows.collect {} }
            runCurrent()
            assertEquals(1, api.questions)
            second.cancel()
        }
        runTest {
            val scope = CoroutineScope(StandardTestDispatcher(testScheduler))
            val repository = ServerMarketRepository(api, { now }, scope)
            launch { repository.rows.collect {} }.also { runCurrent() }.cancel()
            advanceTimeBy(5_001)
            val asked = api.questions
            advanceTimeBy(60_000)
            assertEquals(asked, api.questions)
            scope.cancel()
        }
    }

    @Test fun `an unknown market fails without stopping the rest`() =
        runTest {
            val scope = CoroutineScope(StandardTestDispatcher(testScheduler))
            val seen = mutableListOf<DataState<*>>()
            val chart = launch { ServerMarketRepository(api, { now }, scope).candles(InstrumentId("NOPE"), Timeframe.H1).collect { seen += it } }
            runCurrent()
            chart.cancel()
            scope.cancel()
            assertEquals(listOf(DataState.Failure<Any>(FailureReason.UNKNOWN)), seen)
        }
}
