package com.ciber.trade.core.network

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.Role
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.rule.Freshness
import com.ciber.trade.core.domain.rule.QuoteState
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException
import java.math.BigDecimal
import java.time.Instant

class NetworkTest {
    private val now = Instant.ofEpochSecond(1_800_000_000)

    private fun String.d() = BigDecimal(this)

    private val btc = InstrumentDto("BTCUSDT", "crypto", "BTC", "USDT", 2, "1".d(), "0.00001".d(), "0.00001".d())
    private val ticker = TickerDto("94210.49".d(), "94210.51".d(), "94210.50".d(), "1.24".d(), now.epochSecond)

    @Test fun `decimals keep every digit, from text and from numbers`() {
        assertEquals("0.1".d(), Json.decodeFromString(DecimalSerializer, "0.1"))
        assertEquals("0.30000000000000004".d(), Json.decodeFromString(DecimalSerializer, "\"0.30000000000000004\""))
        assertEquals("123456789012345678.123456789".d(), Json.decodeFromString(DecimalSerializer, "123456789012345678.123456789"))
        assertEquals("\"100\"", Json.encodeToString(DecimalSerializer, "1E+2".d()))
        assertThrows(SerializationException::class.java) { Json.decodeFromString(DecimalSerializer, "\"abc\"") }
        assertThrows(SerializationException::class.java) { Json.decodeFromString(DecimalSerializer, "null") }
    }

    @Test fun `paths are filled in safely`() {
        assertEquals("/api/v1/analysis/BTCUSDT", Endpoint.ANALYSIS.url("symbol" to "BTCUSDT"))
        assertThrows(IllegalArgumentException::class.java) { Endpoint.ANALYSIS.url("symbol" to "../bot/kill") }
        assertThrows(IllegalArgumentException::class.java) { Endpoint.ANALYSIS.url() }
        assertThrows(IllegalArgumentException::class.java) { Endpoint.RISK.url("symbol" to "X") }
    }

    @Test fun `the app has no way to send an order`() {
        assertTrue(Endpoint.entries.none { it.path == "/bot/order" || it.path == "/bot/mode" })
    }

    @Test fun `a ticker becomes a quote with its origin and age`() {
        val instrument = btc.toDomain()!!
        val live = MarketSourceDto("binance", simulated = false, connected = true, fresh = true).toDomain()
        val quote = ticker.toDomain(instrument, live, now)!!
        assertEquals("1.24".d(), quote.changePercent)
        assertEquals(QuoteState.Live, Freshness.stateOf(quote, AssetClass.CRYPTO, now))
        assertEquals(QuoteState.Stale(java.time.Duration.ofSeconds(12)), Freshness.stateOf(quote, AssetClass.CRYPTO, now.plusSeconds(12)))
        val simulated = MarketSourceDto("sim", simulated = true, connected = true, fresh = true).toDomain()
        assertEquals(SourceKind.SIMULATED, simulated.kind)
        assertEquals(QuoteState.Simulated, Freshness.stateOf(ticker.toDomain(instrument, simulated, now), AssetClass.CRYPTO, now))
    }

    @Test fun `impossible numbers are left out`() {
        val instrument = btc.toDomain()!!
        val source = MarketSourceDto("binance", simulated = false, connected = true, fresh = true).toDomain()
        assertNull(ticker.copy(bid = "0".d()).toDomain(instrument, source, now))
        assertNull(ticker.copy(ask = "1".d()).toDomain(instrument, source, now))
        assertNull(btc.copy(assetClass = "nft").toDomain())
        val good = CandleDto(0, "10".d(), "12".d(), "9".d(), "11".d(), "5".d())
        val bad = good.copy(high = "8".d())
        assertEquals(1, CandlesDto("BTCUSDT", "1h", listOf(good, bad)).toDomain().size)
    }

    @Test fun `an unknown role gets the smallest rights`() {
        assertEquals(Role.OWNER, UserDto(1, "a@b.uz", "admin", "uz", true).toDomain().role)
        assertEquals(Role.VIEWER, UserDto(1, "a@b.uz", "superuser", "uz", true).toDomain().role)
    }

    @Test fun `failures say what happened and keep the last value`() {
        assertEquals(FailureReason.UNAUTHORIZED, ApiFailures.fromStatus(401, "invalid_token").reason)
        assertEquals(FailureReason.BROKER_DISCONNECTED, ApiFailures.fromStatus(503, "broker_unavailable").reason)
        assertEquals(FailureReason.SERVER, ApiFailures.fromStatus(500, "internal_error").reason)
        assertEquals(FailureReason.OFFLINE, ApiFailures.fromException(IOException("no route")).reason)
        assertEquals(DataState.Failure(FailureReason.OFFLINE, 5), ApiFailures.fromException(IOException()).toDataState(lastKnown = 5))
    }

    @Test fun `secrets do not appear in text`() {
        val request = LoginRequest("ism@misol.uz", "juda-maxfiy", "123456").toString()
        assertFalse("juda-maxfiy" in request || "123456" in request || "misol" in request)
        val session = SessionResponse("access", "refresh", UserDto(1, "a@b.uz", "viewer", "uz", false)).toString()
        assertFalse("access" in session || "refresh" in session)
    }
}
