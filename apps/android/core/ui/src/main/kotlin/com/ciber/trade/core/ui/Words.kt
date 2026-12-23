package com.ciber.trade.core.ui

import androidx.annotation.StringRes
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.designsystem.component.BadgeShape
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.model.Verdict
import com.ciber.trade.core.domain.rule.QuoteState

val AssetClass.badge: BadgeShape
    get() =
        when (this) {
            AssetClass.CRYPTO -> BadgeShape.CRYPTO
            AssetClass.FOREX -> BadgeShape.FOREX
            AssetClass.METAL, AssetClass.COMMODITY -> BadgeShape.METAL
            AssetClass.INDEX -> BadgeShape.INDEX
            AssetClass.STOCK -> BadgeShape.STOCK
        }

@get:StringRes
val AssetClass.label: Int
    get() =
        when (this) {
            AssetClass.CRYPTO -> R.string.class_crypto
            AssetClass.FOREX -> R.string.class_forex
            AssetClass.METAL -> R.string.class_metal
            AssetClass.COMMODITY -> R.string.class_commodity
            AssetClass.INDEX -> R.string.class_index
            AssetClass.STOCK -> R.string.class_stock
        }

@get:StringRes
val Timeframe.label: Int
    get() =
        when (this) {
            Timeframe.M1 -> R.string.timeframe_m1
            Timeframe.M5 -> R.string.timeframe_m5
            Timeframe.M15 -> R.string.timeframe_m15
            Timeframe.H1 -> R.string.timeframe_h1
            Timeframe.H4 -> R.string.timeframe_h4
            Timeframe.D1 -> R.string.timeframe_d1
        }

@get:StringRes
val Verdict.label: Int
    get() =
        when (this) {
            Verdict.SELL -> R.string.verdict_sell
            Verdict.WAIT -> R.string.verdict_wait
            Verdict.BUY -> R.string.verdict_buy
        }

val Verdict.tone: Tone
    get() =
        when (this) {
            Verdict.SELL -> Tone.NEGATIVE
            Verdict.WAIT -> Tone.ACCENT
            Verdict.BUY -> Tone.POSITIVE
        }

data class FailureWords(
    @StringRes val title: Int,
    @StringRes val text: Int,
)

val FailureReason.words: FailureWords
    get() =
        when (this) {
            FailureReason.OFFLINE -> FailureWords(R.string.failure_offline_title, R.string.failure_offline_text)
            FailureReason.UNAUTHORIZED -> FailureWords(R.string.failure_unauthorized_title, R.string.failure_unauthorized_text)
            FailureReason.BROKER_DISCONNECTED -> FailureWords(R.string.failure_broker_title, R.string.failure_broker_text)
            FailureReason.SERVER, FailureReason.UNKNOWN -> FailureWords(R.string.failure_server_title, R.string.failure_server_text)
        }

/** What to say about a price. Null for a live one: nothing needs explaining then. */
@Composable
fun QuoteState.words(): String? =
    when (this) {
        QuoteState.Live -> null
        QuoteState.Sample -> stringResource(R.string.quote_sample)
        QuoteState.Simulated -> stringResource(R.string.quote_simulated)
        QuoteState.Delayed -> stringResource(R.string.quote_delayed)
        QuoteState.MarketClosed -> stringResource(R.string.quote_closed)
        QuoteState.Unavailable -> stringResource(R.string.quote_unavailable)
        is QuoteState.Stale -> stringResource(R.string.quote_stale)
    }

val QuoteState.tone: Tone
    get() =
        when (this) {
            QuoteState.Live -> Tone.POSITIVE
            QuoteState.Sample -> Tone.ACCENT
            QuoteState.MarketClosed -> Tone.NEUTRAL
            QuoteState.Simulated, QuoteState.Delayed, QuoteState.Unavailable, is QuoteState.Stale -> Tone.WARNING
        }
