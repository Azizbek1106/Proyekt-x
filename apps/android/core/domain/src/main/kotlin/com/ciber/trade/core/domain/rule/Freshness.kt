package com.ciber.trade.core.domain.rule

import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.MarketQuote
import com.ciber.trade.core.domain.model.MarketStatus
import com.ciber.trade.core.domain.model.SourceKind
import java.time.Duration
import java.time.Instant

/** What may be said about a price. Only [Live] may be called live, and only [Live] may ever open a trade. */
sealed interface QuoteState {
    data object Live : QuoteState

    /** The source sends this price late on purpose. */
    data object Delayed : QuoteState

    /** Older than its limit. [age] is null when the clock and the source disagree. */
    data class Stale(
        val age: Duration?,
    ) : QuoteState

    data object MarketClosed : QuoteState

    data object Simulated : QuoteState

    data object Sample : QuoteState

    data object Unavailable : QuoteState

    val allowsTrading: Boolean get() = this is Live
}

/** Age limits from docs/ciber-trade/DECISIONS.md, ADR-005. */
object Freshness {
    private val CRYPTO_LIMIT: Duration = Duration.ofSeconds(10)
    private val DEFAULT_LIMIT: Duration = Duration.ofSeconds(30)

    /** A source clock may run a little ahead of the phone. More than this is not trusted. */
    private val CLOCK_TOLERANCE: Duration = Duration.ofSeconds(5)

    fun limit(assetClass: AssetClass): Duration = if (assetClass == AssetClass.CRYPTO) CRYPTO_LIMIT else DEFAULT_LIMIT

    fun stateOf(
        quote: MarketQuote?,
        assetClass: AssetClass,
        now: Instant,
    ): QuoteState {
        if (quote == null) return QuoteState.Unavailable
        when (quote.source.kind) {
            SourceKind.SAMPLE -> return QuoteState.Sample
            SourceKind.SIMULATED -> return QuoteState.Simulated
            SourceKind.LIVE -> Unit
        }
        val age = Duration.between(quote.sourceTime, now)
        return when {
            quote.marketStatus == MarketStatus.CLOSED -> QuoteState.MarketClosed
            quote.delayedBySource -> QuoteState.Delayed
            age < CLOCK_TOLERANCE.negated() -> QuoteState.Stale(age = null)
            age > limit(assetClass) -> QuoteState.Stale(age)
            else -> QuoteState.Live
        }
    }
}
