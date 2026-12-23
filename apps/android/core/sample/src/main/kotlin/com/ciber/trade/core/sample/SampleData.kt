package com.ciber.trade.core.sample

import com.ciber.trade.core.common.LocalizedText
import com.ciber.trade.core.domain.model.AccountKind
import com.ciber.trade.core.domain.model.AgentVotes
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.Estimate
import com.ciber.trade.core.domain.model.Evidence
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.MarketInstrument
import com.ciber.trade.core.domain.model.MarketQuote
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.MarketStatus
import com.ciber.trade.core.domain.model.Money
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.Position
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.model.TradeSide
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.Instant
import kotlin.random.Random

/**
 * Fixed numbers for the design, the same as in the Figma file. Every quote carries [SourceKind.SAMPLE], so the rest of
 * the app cannot take them for market prices: they are labelled on screen and can never open a trade.
 */
object SampleData {
    val source = DataSource("CIBER TRADE", SourceKind.SAMPLE)
    private const val ACCOUNT_CURRENCY = "USD"

    private fun coin(id: String, name: String, description: String, code: String, digits: Int, step: String) =
        MarketInstrument(InstrumentId(id), name, description, code, AssetClass.CRYPTO, ACCOUNT_CURRENCY, digits, step.toBigDecimal(), step.toBigDecimal())

    private fun other(id: String, name: String, description: String, code: String, kind: AssetClass, digits: Int, contract: String) =
        MarketInstrument(InstrumentId(id), name, description, code, kind, ACCOUNT_CURRENCY, digits, "0.01".toBigDecimal(), "0.01".toBigDecimal(), contract.toBigDecimal())

    val btc = coin("BTCUSDT", "BTC/USDT", "Bitcoin", "BTC", 2, "0.00001")
    val eth = coin("ETHUSDT", "ETH/USDT", "Ethereum", "ETH", 2, "0.001")
    val eur = other("EURUSD", "EUR/USD", "Euro / US dollar", "EU", AssetClass.FOREX, 5, "100000")
    val gold = other("XAUUSD", "XAU/USD", "Gold", "XAU", AssetClass.METAL, 2, "100")

    /** Instrument, last price, previous close. */
    private val prices: List<Triple<MarketInstrument, String, String>> =
        listOf(
            Triple(eth, "3312.40", "3284.16"),
            Triple(btc, "94210.50", "93056.60"),
            Triple(coin("SOLUSDT", "SOL/USDT", "Solana", "SOL", 2, "0.01"), "188.32", "180.90"),
            Triple(coin("BNBUSDT", "BNB/USDT", "BNB", "BNB", 2, "0.001"), "652.10", "654.98"),
            Triple(coin("ADAUSDT", "ADA/USDT", "Cardano", "ADA", 4, "1"), "0.8915", "0.8915"),
            Triple(eur, "1.08420", "1.08616"),
            Triple(other("GBPUSD", "GBP/USD", "British pound / US dollar", "GU", AssetClass.FOREX, 5, "100000"), "1.26715", "1.26601"),
            Triple(gold, "2648.30", "2655.10"),
            Triple(other("XAGUSD", "XAG/USD", "Silver", "XAG", AssetClass.METAL, 2, "5000"), "30.42", "30.84"),
            Triple(other("BRENT", "Brent", "Crude oil", "BRN", AssetClass.COMMODITY, 2, "1000"), "72.16", "71.74"),
            Triple(other("US500", "US 500", "500 US companies", "US5", AssetClass.INDEX, 2, "1"), "6012.50", "5989.74"),
            Triple(other("AAPL", "AAPL", "Apple", "AA", AssetClass.STOCK, 2, "1"), "241.80", "240.55"),
            Triple(other("NVDA", "NVDA", "NVIDIA", "NV", AssetClass.STOCK, 2, "1"), "138.25", "135.75"),
        )

    fun rows(now: Instant): List<MarketRow> =
        prices.map { (instrument, last, previous) ->
            val price = last.toBigDecimal()
            val tick = BigDecimal.ONE.movePointLeft(instrument.priceDigits)
            val quote =
                MarketQuote(
                    instrument = instrument.id,
                    bid = price - tick,
                    ask = price + tick,
                    last = price,
                    previousClose = previous.toBigDecimal(),
                    source = source,
                    sourceTime = now,
                    receivedAt = now,
                    marketStatus = if (instrument.assetClass == AssetClass.INDEX || instrument.assetClass == AssetClass.STOCK) MarketStatus.CLOSED else MarketStatus.OPEN,
                )
            MarketRow(instrument, quote, walk(previous.toBigDecimal(), price, TRAIL_POINTS, seed(instrument.id)))
        }

    fun candles(instrument: InstrumentId, timeframe: Timeframe, now: Instant): List<MarketCandle> {
        val (info, last, previous) = prices.firstOrNull { it.first.id == instrument } ?: return emptyList()
        val closes = walk(previous.toBigDecimal(), last.toBigDecimal(), CANDLES + 1, seed(instrument) + timeframe.ordinal)
        val random = Random(seed(instrument) * 31 + timeframe.ordinal)
        val lastOpen = now.epochSecond / timeframe.seconds * timeframe.seconds
        return (1..CANDLES).map { i ->
            val open = closes[i - 1]
            val close = closes[i]
            val wick = (last.toBigDecimal() - previous.toBigDecimal()).abs().max(last.toBigDecimal().movePointLeft(3))
            fun part() = wick.multiply(random.nextInt(2, 22).toBigDecimal()).movePointLeft(2).setScale(info.priceDigits, RoundingMode.HALF_UP)
            MarketCandle(
                openTime = Instant.ofEpochSecond(lastOpen - (CANDLES - i) * timeframe.seconds),
                open = open,
                high = open.max(close) + part(),
                low = open.min(close) - part(),
                close = close,
                volume = random.nextInt(20, 100).toBigDecimal(),
            )
        }
    }

    fun portfolio(now: Instant): Portfolio {
        fun position(id: String, instrument: MarketInstrument, side: TradeSide, volume: String, entry: String, current: String, stop: String, target: String) =
            Position(id, instrument, side, volume.toBigDecimal(), entry.toBigDecimal(), current.toBigDecimal(), stop.toBigDecimal(), target.toBigDecimal(), now, ACCOUNT_CURRENCY)
        return Portfolio(
            kind = AccountKind.SAMPLE,
            balance = Money.of("10218.79", ACCOUNT_CURRENCY),
            dayStartEquity = Money.of("10186.20", ACCOUNT_CURRENCY),
            positions =
                listOf(
                    position("sample-1", btc, TradeSide.BUY, "0.02", "93480.00", "94210.50", "92900.00", "95200.00"),
                    position("sample-2", eur, TradeSide.SELL, "0.10", "1.08610", "1.08420", "1.08860", "1.08110"),
                    position("sample-3", gold, TradeSide.BUY, "0.01", "2652.10", "2648.30", "2641.10", "2674.10"),
                ),
            performance = walk("10186.20".toBigDecimal(), "10248.60".toBigDecimal(), PERFORMANCE_POINTS, 21),
            updatedAt = now,
        )
    }

    val covered: List<InstrumentId> = listOf(eth.id, btc.id)

    fun report(instrument: InstrumentId, now: Instant): AnalysisReport? =
        when (instrument) {
            eth.id ->
                AnalysisReport(
                    instrument = eth.id,
                    timeframe = Timeframe.H1,
                    createdAt = now,
                    source = source,
                    estimate = Estimate(centre = 0.83, uncertainty = 0.10),
                    summary =
                        LocalizedText(
                            uz = "Narx oʻrtacha chiziqlardan yuqorida va tayanch ikki marta ushlab qoldi. Kunlik grafik hali qarshi.",
                            ru = "Цена выше средних, поддержка устояла дважды. Дневной график пока против.",
                            en = "Price is above its averages and support held twice. The daily chart still disagrees.",
                        ),
                    evidence =
                        listOf(
                            Evidence(
                                true,
                                LocalizedText("Narx EMA 50 dan yuqorida yopildi", "Цена закрылась выше EMA 50", "Price closed above EMA 50"),
                                LocalizedText("Ketma-ket uchinchi sham", "Третья свеча подряд", "Third candle in a row"),
                            ),
                            Evidence(
                                true,
                                LocalizedText("Tayanch 3 286 ikki marta ushlab qoldi", "Поддержка 3 286 устояла дважды", "Support at 3,286 held twice"),
                                LocalizedText("04:00 va 07:00 da qaytgan", "Отскок в 04:00 и 07:00", "Bounced at 04:00 and 07:00"),
                            ),
                            Evidence(
                                false,
                                LocalizedText("Kunlik grafik hali pasayishda", "Дневной график ещё снижается", "The daily chart is still falling"),
                                LocalizedText("Katta yoʻnalish bu xulosaga qarshi", "Старший тренд против этого вывода", "The larger trend is against this view"),
                            ),
                        ),
                    votes = AgentVotes(agree = 9, neutral = 4, against = 2),
                    invalidation =
                        LocalizedText(
                            uz = "1 soatlik sham 3 268,00 dan past yopilsa, bu tahlil kuchini yoʻqotadi.",
                            ru = "Если часовая свеча закроется ниже 3 268,00, анализ теряет силу.",
                            en = "If a 1-hour candle closes below 3,268.00, this analysis no longer holds.",
                        ),
                )
            btc.id ->
                AnalysisReport(
                    instrument = btc.id,
                    timeframe = Timeframe.H1,
                    createdAt = now,
                    source = source,
                    estimate = Estimate(centre = 0.52, uncertainty = 0.25),
                    summary =
                        LocalizedText(
                            uz = "Bir soatlik grafik oʻsishni, toʻrt soatlik esa pasayishni koʻrsatyapti. Belgilar zid, shuning uchun kutgan maʼqul.",
                            ru = "Часовой график растёт, четырёхчасовой снижается. Сигналы противоречат друг другу, лучше подождать.",
                            en = "The 1-hour chart is rising while the 4-hour chart is falling. The signs disagree, so waiting is better.",
                        ),
                    evidence =
                        listOf(
                            Evidence(
                                true,
                                LocalizedText("1 soatlik grafikda choʻqqilar koʻtarilmoqda", "На часовом графике растут максимумы", "Highs are rising on the 1-hour chart"),
                                LocalizedText("Oxirgi uchta choʻqqi", "Последние три максимума", "The last three highs"),
                            ),
                            Evidence(
                                false,
                                LocalizedText("4 soatlik trend pastga", "Четырёхчасовой тренд вниз", "The 4-hour trend points down"),
                                LocalizedText("Narx EMA 50 dan past", "Цена ниже EMA 50", "Price is below EMA 50"),
                            ),
                        ),
                    votes = AgentVotes(agree = 5, neutral = 6, against = 4),
                    invalidation =
                        LocalizedText(
                            uz = "Narx 95 100 dan yuqorida yoki 93 200 dan pastda yopilsa, tahlil qayta hisoblanadi.",
                            ru = "Если цена закроется выше 95 100 или ниже 93 200, анализ пересчитывается.",
                            en = "If price closes above 95,100 or below 93,200, the analysis is made again.",
                        ),
                )
            else -> null
        }

    /** A repeatable wobbling line from [from] to [to]. The ends are exact. */
    private fun walk(from: BigDecimal, to: BigDecimal, points: Int, seed: Int): List<BigDecimal> {
        val random = Random(seed)
        val scale = maxOf(from.scale(), to.scale())
        val swing = (to - from).abs().max(to.movePointLeft(3))
        return (0 until points).map { i ->
            if (i == 0) return@map from.setScale(scale)
            if (i == points - 1) return@map to.setScale(scale)
            val straight = from + (to - from) * i.toBigDecimal().divide((points - 1).toBigDecimal(), 8, RoundingMode.HALF_UP)
            (straight + swing * random.nextInt(-30, 31).toBigDecimal().movePointLeft(2)).setScale(scale, RoundingMode.HALF_UP)
        }
    }

    private fun seed(id: InstrumentId): Int = id.value.fold(7) { sum, c -> sum * 31 + c.code }

    private const val TRAIL_POINTS = 18
    private const val CANDLES = 48
    private const val PERFORMANCE_POINTS = 48
}
