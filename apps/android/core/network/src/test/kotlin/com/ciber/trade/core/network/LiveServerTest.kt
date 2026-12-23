package com.ciber.trade.core.network

import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.repository.ServerCheck
import com.ciber.trade.core.domain.rule.QuoteState
import com.ciber.trade.core.domain.usecase.quotedAt
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.time.Instant

/**
 * The app's client against the real server from apps/backend. GitHub Actions starts one in demo mode on its simulator and
 * sets CIBER_LIVE_SERVER; without that the test is skipped.
 */
class LiveServerTest {
    @Test fun `reads the real server`() {
        val text = System.getenv("CIBER_LIVE_SERVER")
        assumeTrue("No server to test against", text != null)
        val address = ServerAddress.orNull(text)!!
        val transport = UrlConnectionTransport()
        val scope = CoroutineScope(Dispatchers.Default + Job())
        runBlocking {
            withTimeout(60_000) {
                val check = HttpServerGateway(transport).check(address)
                assertTrue("$check", check is ServerCheck.Reachable)
                val repository = ServerMarketRepository(HttpMarketApi(address, transport), { Instant.now() }, scope)
                val rows = repository.rows.first { state -> state.valueOrNull?.any { it.quote != null } == true }.valueOrNull!!
                println("Markets: " + rows.joinToString { "${it.instrument.name} ${it.quote?.last}" })
                assertTrue(rows.size >= 4)
                assertTrue("Simulated prices must say so", rows.quotedAt(Instant.now()).filter { it.row.quote != null }.all { it.state == QuoteState.Simulated })
                val eth = rows.first { it.instrument.id.value == "ETHUSDT" }.instrument
                for (timeframe in Timeframe.entries) {
                    val candles = repository.candles(eth.id, timeframe).first().valueOrNull.orEmpty()
                    println("${eth.name} ${timeframe.code}: ${candles.size} candles")
                    assertTrue("${timeframe.code}: ${candles.size}", candles.size >= 10)
                    assertEquals(candles.sortedBy { it.openTime }, candles)
                }
            }
        }
        scope.cancel()
    }
}
