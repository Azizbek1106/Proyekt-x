package com.ciber.trade.core.network

import com.ciber.trade.core.domain.model.AccessStatus
import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.MarketInstrument
import com.ciber.trade.core.domain.model.MarketQuote
import com.ciber.trade.core.domain.model.MarketStatus
import com.ciber.trade.core.domain.model.Role
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.model.User
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.Instant

/** Null for an asset class this version does not know: the market is left out instead of being shown as something else. */
fun InstrumentDto.toDomain(): MarketInstrument? {
    val kind =
        when (assetClass) {
            "crypto" -> AssetClass.CRYPTO
            "forex" -> AssetClass.FOREX
            "metal" -> AssetClass.METAL
            "index" -> AssetClass.INDEX
            else -> return null
        }
    return MarketInstrument(
        id = InstrumentId(symbol),
        name = if (kind == AssetClass.INDEX) symbol else "$base/$quote",
        description = base,
        code = base.take(MAX_CODE),
        assetClass = kind,
        quoteCurrency = quote,
        priceDigits = digits,
        volumeStep = volumeStep,
        minVolume = minVolume,
        contractSize = contractSize,
    )
}

fun MarketSourceDto.toDomain(): DataSource = DataSource(source, if (simulated) SourceKind.SIMULATED else SourceKind.LIVE)

/** Null when the numbers cannot be a real quote (a zero price, an ask below the bid): shown as "no price". */
fun TickerDto.toDomain(
    instrument: MarketInstrument,
    source: DataSource,
    receivedAt: Instant,
): MarketQuote? {
    if (bid.signum() <= 0 || ask < bid || mid.signum() <= 0) return null
    // The server sends the change, not the previous close, so the close is worked back from it
    val factor = BigDecimal.ONE + changePercent.movePointLeft(2)
    val previous = if (factor.signum() > 0) mid.divide(factor, instrument.priceDigits + 2, RoundingMode.HALF_UP) else null
    return MarketQuote(
        instrument = instrument.id,
        bid = bid,
        ask = ask,
        last = mid,
        previousClose = previous,
        source = source,
        sourceTime = Instant.ofEpochSecond(time),
        receivedAt = receivedAt,
        marketStatus = if (instrument.assetClass == AssetClass.CRYPTO) MarketStatus.OPEN else MarketStatus.UNKNOWN,
    )
}

/** Candles that cannot exist (high below low, for example) are dropped rather than drawn. */
fun CandlesDto.toDomain(): List<MarketCandle> =
    candles.mapNotNull { c ->
        val possible = c.high >= c.open.max(c.close) && c.low <= c.open.min(c.close) && c.low.signum() > 0 && c.volume.signum() >= 0
        if (possible) MarketCandle(Instant.ofEpochSecond(c.time), c.open, c.high, c.low, c.close, c.volume) else null
    }

/** An unknown role gets the smallest rights. */
fun UserDto.toDomain(): User =
    User(
        id = id.toString(),
        name = email.substringBefore('@'),
        email = email,
        role =
            when (role) {
                "admin" -> Role.OWNER
                "trader" -> Role.TRADER
                else -> Role.VIEWER
            },
        access = AccessStatus.APPROVED,
        secondFactorEnabled = totpEnabled,
    )

private const val MAX_CODE = 3
