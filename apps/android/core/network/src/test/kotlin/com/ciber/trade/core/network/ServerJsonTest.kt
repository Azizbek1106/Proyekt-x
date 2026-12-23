package com.ciber.trade.core.network

import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Test
import java.math.BigDecimal

/** Answers in the server's own shape (app/domain/types.py, app/api/deps.py). Needs the serialization compiler plugin. */
class ServerJsonTest {
    private val json = Json { ignoreUnknownKeys = true }

    @Test fun `reads an instrument with its ticker`() {
        val text =
            """{"symbol":"EURUSD","asset_class":"forex","base":"EUR","quote":"USD","contract_size":"100000","tick_size":"0.00001",
            "volume_step":"0.01","min_volume":"0.01","max_volume":"100","pip_size":"0.0001","digits":5,
            "ticker":{"bid":"1.08415","ask":"1.08425","mid":"1.08420","spread":"0.00010","change_pct":-0.18,"time":1800000000}}"""
        val dto = json.decodeFromString<InstrumentDto>(text)
        assertEquals(BigDecimal("1.08420"), dto.ticker?.mid)
        assertEquals(BigDecimal("-0.18"), dto.ticker?.changePercent)
    }

    @Test fun `reads candles sent as numbers without losing digits`() {
        val dto = json.decodeFromString<CandlesDto>("""{"symbol":"BTCUSDT","tf":"1h","candles":[{"time":1800000000,"open":94210.1,"high":94300.55,"low":94100.0,"close":94210.5,"volume":12.345}]}""")
        assertEquals(BigDecimal("94210.1"), dto.candles.single().open)
    }

    @Test fun `reads the error body`() {
        val body = json.decodeFromString<ApiErrorBody>("""{"detail":{"code":"unknown_symbol","params":{"symbol":"XYZ"}}}""")
        assertEquals("unknown_symbol", body.detail.code)
    }
}
