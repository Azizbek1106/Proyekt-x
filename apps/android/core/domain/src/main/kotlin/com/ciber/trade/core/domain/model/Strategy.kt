package com.ciber.trade.core.domain.model

import java.math.BigDecimal
import java.time.Instant

data class Strategy(
    val id: String,
    val name: String,
    val enabled: Boolean,
)

/** The costs a backtest used. Shown beside every result. */
data class BacktestAssumptions(
    val spreadPercent: BigDecimal,
    val commissionPercent: BigDecimal,
    val slippageTicks: Int,
)

data class BacktestResult(
    val strategy: String,
    val instrument: InstrumentId,
    val from: Instant,
    val to: Instant,
    val trades: Int,
    val netPercent: BigDecimal,
    val profitFactor: BigDecimal?,
    val maxDrawdownPercent: BigDecimal,
    val bothHalvesProfitable: Boolean,
    val assumptions: BacktestAssumptions,
) {
    /** The same gate as the server's backtester (app/backtest/engine.py). All four must pass. */
    val passesGate: Boolean
        get() =
            trades >= MIN_TRADES &&
                profitFactor != null &&
                profitFactor >= MIN_PROFIT_FACTOR &&
                maxDrawdownPercent <= MAX_DRAWDOWN &&
                bothHalvesProfitable

    companion object {
        const val MIN_TRADES = 100
        val MIN_PROFIT_FACTOR = BigDecimal("1.2")
        val MAX_DRAWDOWN = BigDecimal("20")
    }
}

enum class RiskProfile(
    val riskPerTradePercent: BigDecimal,
) {
    CAREFUL(BigDecimal("0.25")),
    BALANCED(BigDecimal("0.5")),
    ACTIVE(BigDecimal("1")),
}
