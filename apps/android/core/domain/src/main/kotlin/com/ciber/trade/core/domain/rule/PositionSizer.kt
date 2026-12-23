package com.ciber.trade.core.domain.rule

import com.ciber.trade.core.domain.model.MarketInstrument
import com.ciber.trade.core.domain.model.Money
import com.ciber.trade.core.domain.model.TradeSide
import java.math.BigDecimal
import java.math.RoundingMode

/** Hard limits of the server (app/core/config.py). The app shows them; the server enforces them. */
object HardLimits {
    val RISK_PER_TRADE_PERCENT = BigDecimal("2.0")
    val SMALL_ACCOUNT = BigDecimal("50")
    val SMALL_ACCOUNT_RISK_PERCENT = BigDecimal("0.1")
    val DAILY_LOSS_PERCENT = BigDecimal("5.0")
}

sealed interface SizeResult {
    data class Sized(
        val volume: BigDecimal,
        val moneyAtRisk: Money,
        val usedRiskPercent: BigDecimal,
    ) : SizeResult

    data class Refused(
        val reason: Reason,
    ) : SizeResult

    enum class Reason { STOP_AT_ENTRY, STOP_ON_WRONG_SIDE, RISK_ABOVE_LIMIT, NO_EQUITY, BELOW_MINIMUM_VOLUME }
}

/**
 * Volume from the risk the user accepts and the distance to the stop-loss. A preview for the calculator screen: it never
 * authorises a trade. Every order is checked again by the server's risk officer.
 */
object PositionSizer {
    private const val SCALE = 12

    fun size(
        equity: Money,
        riskPercent: BigDecimal,
        side: TradeSide,
        entry: BigDecimal,
        stopLoss: BigDecimal,
        instrument: MarketInstrument,
    ): SizeResult {
        val distance = (entry - stopLoss) * side.sign.toBigDecimal()
        val reason =
            when {
                equity.amount.signum() <= 0 -> SizeResult.Reason.NO_EQUITY
                riskPercent.signum() <= 0 || riskPercent > HardLimits.RISK_PER_TRADE_PERCENT -> SizeResult.Reason.RISK_ABOVE_LIMIT
                distance.signum() == 0 -> SizeResult.Reason.STOP_AT_ENTRY
                distance.signum() < 0 -> SizeResult.Reason.STOP_ON_WRONG_SIDE
                else -> null
            }
        if (reason != null) return SizeResult.Refused(reason)

        val risk = if (equity.amount < HardLimits.SMALL_ACCOUNT) riskPercent.min(HardLimits.SMALL_ACCOUNT_RISK_PERCENT) else riskPercent
        // movePointLeft, not "/ 100": Kotlin's / keeps the scale of the left side and would round a small budget to zero
        val budget = (equity.amount * risk).movePointLeft(2)
        val lossPerVolume = distance * instrument.contractSize
        // Always down to the step: rounding up would risk more than the user accepted
        val steps = budget.divide(lossPerVolume, SCALE, RoundingMode.DOWN).divide(instrument.volumeStep, 0, RoundingMode.DOWN)
        val volume = steps * instrument.volumeStep
        return if (volume < instrument.minVolume) {
            SizeResult.Refused(SizeResult.Reason.BELOW_MINIMUM_VOLUME)
        } else {
            SizeResult.Sized(volume, Money(volume * lossPerVolume, equity.currency), risk)
        }
    }
}
