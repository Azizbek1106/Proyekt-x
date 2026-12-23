package com.ciber.trade.core.domain.model

import java.math.BigDecimal
import java.math.RoundingMode
import java.time.Instant

@JvmInline
value class InstrumentId(
    val value: String,
) {
    init {
        require(value.isNotBlank() && value.all { it.isLetterOrDigit() }) { "Not an instrument id: $value" }
    }
}

enum class AssetClass { CRYPTO, FOREX, METAL, COMMODITY, INDEX, STOCK }

enum class MarketStatus { OPEN, CLOSED, PRE_MARKET, POST_MARKET, UNKNOWN }

data class MarketInstrument(
    val id: InstrumentId,
    /** As people write it: "ETH/USDT". */
    val name: String,
    val description: String,
    /** Two or three letters for the badge. */
    val code: String,
    val assetClass: AssetClass,
    val quoteCurrency: String,
    val priceDigits: Int,
    val volumeStep: BigDecimal,
    val minVolume: BigDecimal,
    /** Units of the asset in a volume of 1: 100,000 for a currency lot, 1 for a coin. */
    val contractSize: BigDecimal = BigDecimal.ONE,
)

enum class SourceKind {
    /** A real exchange or broker. */
    LIVE,

    /** Prices made by the simulator. */
    SIMULATED,

    /** Fixed numbers shipped with the app to show the design. Never a market price. */
    SAMPLE,
}

data class DataSource(
    val name: String,
    val kind: SourceKind,
)

/** A price with its origin and age. All times are UTC. */
data class MarketQuote(
    val instrument: InstrumentId,
    val bid: BigDecimal,
    val ask: BigDecimal,
    val last: BigDecimal,
    val previousClose: BigDecimal?,
    val source: DataSource,
    val sourceTime: Instant,
    val receivedAt: Instant,
    val marketStatus: MarketStatus,
    /** The source itself sends this price late, for example a free stock feed. */
    val delayedBySource: Boolean = false,
) {
    init {
        require(last.signum() > 0 && bid.signum() > 0 && ask >= bid) { "Impossible quote for ${instrument.value}: $bid / $ask / $last" }
    }

    /** Change against the previous close in percent, or null when the close is not known. */
    val changePercent: BigDecimal?
        get() =
            previousClose?.takeIf { it.signum() > 0 }?.let {
                (last - it).multiply(BigDecimal(100)).divide(it, 2, RoundingMode.HALF_UP)
            }
}

enum class Timeframe(
    val code: String,
    val seconds: Long,
) {
    M1("1m", 60),
    M5("5m", 300),
    M15("15m", 900),
    H1("1h", 3_600),
    H4("4h", 14_400),
    D1("1d", 86_400),
    ;

    companion object {
        fun fromCode(code: String): Timeframe? = entries.firstOrNull { it.code == code }
    }
}

data class MarketCandle(
    /** When the candle opened, UTC. */
    val openTime: Instant,
    val open: BigDecimal,
    val high: BigDecimal,
    val low: BigDecimal,
    val close: BigDecimal,
    val volume: BigDecimal,
) {
    init {
        require(high >= open && high >= close && low <= open && low <= close && low.signum() > 0) { "Impossible candle at $openTime" }
        require(volume.signum() >= 0) { "Negative volume at $openTime" }
    }

    val isRising: Boolean get() = close >= open
}

data class Watchlist(
    val instruments: List<InstrumentId>,
) {
    operator fun contains(id: InstrumentId): Boolean = id in instruments

    fun toggle(id: InstrumentId): Watchlist = if (id in instruments) Watchlist(instruments - id) else Watchlist(instruments + id)
}

/** One line of a market list. */
data class MarketRow(
    val instrument: MarketInstrument,
    val quote: MarketQuote?,
    /** Closing prices for the small line, oldest first. */
    val trail: List<BigDecimal> = emptyList(),
)
