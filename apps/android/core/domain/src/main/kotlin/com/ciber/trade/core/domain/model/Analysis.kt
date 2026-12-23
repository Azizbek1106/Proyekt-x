package com.ciber.trade.core.domain.model

import com.ciber.trade.core.common.LocalizedText
import com.ciber.trade.core.domain.rule.VerdictRule
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.Instant

enum class Verdict { SELL, WAIT, BUY }

/**
 * Where the analysis stands on a line from "sell" (0) to "buy" (1), and how unsure it is. [uncertainty] is half the
 * width of the band around [centre]. These are not money, so Double is fine here.
 */
data class Estimate(
    val centre: Double,
    val uncertainty: Double,
) {
    init {
        require(centre in 0.0..1.0) { "centre must be 0..1: $centre" }
        require(uncertainty in 0.0..1.0) { "uncertainty must be 0..1: $uncertainty" }
    }

    val low: Double get() = (centre - uncertainty).coerceAtLeast(0.0)
    val high: Double get() = (centre + uncertainty).coerceAtMost(1.0)
}

data class Evidence(
    val supports: Boolean,
    val claim: LocalizedText,
    val detail: LocalizedText,
)

data class AgentVotes(
    val agree: Int,
    val neutral: Int,
    val against: Int,
) {
    init {
        require(agree >= 0 && neutral >= 0 && against >= 0)
    }

    val total: Int get() = agree + neutral + against
}

/**
 * One analysis. It always says when it was made, from which data, how unsure it is and what would make it wrong. The
 * verdict is worked out from the estimate, so it can never disagree with the band the user sees.
 */
data class AnalysisReport(
    val instrument: InstrumentId,
    val timeframe: Timeframe,
    val createdAt: Instant,
    val source: DataSource,
    val estimate: Estimate,
    val summary: LocalizedText,
    val evidence: List<Evidence>,
    val votes: AgentVotes,
    val invalidation: LocalizedText,
) {
    val verdict: Verdict get() = VerdictRule.verdict(estimate)
}

enum class TradeSide(
    val sign: Int,
) {
    BUY(1),
    SELL(-1),
}

/** A proposal, never an order. Nothing in the app turns a signal into an order without the risk check and the user. */
data class TradingSignal(
    val id: String,
    val instrument: InstrumentId,
    val side: TradeSide,
    val entry: BigDecimal,
    val stopLoss: BigDecimal,
    val takeProfit: BigDecimal,
    val createdAt: Instant,
    val expiresAt: Instant,
    val strategy: String,
) {
    init {
        require(expiresAt > createdAt) { "A signal must expire after it was made" }
        require((entry - stopLoss).signum() == side.sign) { "The stop-loss is on the wrong side of the entry" }
        require((takeProfit - entry).signum() == side.sign) { "The target is on the wrong side of the entry" }
    }

    /** Possible gain for each unit of risk. */
    val rewardToRisk: BigDecimal
        get() = (takeProfit - entry).abs().divide((entry - stopLoss).abs(), 2, RoundingMode.HALF_UP)

    fun isExpired(now: Instant): Boolean = now >= expiresAt
}
