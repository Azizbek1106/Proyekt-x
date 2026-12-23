package com.ciber.trade.core.domain.rule

import com.ciber.trade.core.domain.model.Money
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.Position
import java.math.BigDecimal
import java.math.RoundingMode

/** Results and risk of open positions. The quote currency and the account currency are the same in this version. */
object PortfolioMath {
    private const val PROGRESS_SCALE = 4

    fun result(
        position: Position,
        price: BigDecimal,
    ): Money = Money((price - position.entryPrice) * position.side.sign.toBigDecimal() * units(position), position.currency)

    /** What is lost if the stop-loss is hit. Zero once the stop is at the entry or better. */
    fun moneyAtRisk(position: Position): Money {
        val distance = (position.entryPrice - position.stopLoss) * position.side.sign.toBigDecimal()
        return Money(distance.max(BigDecimal.ZERO) * units(position), position.currency)
    }

    fun openResult(portfolio: Portfolio): Money? {
        var sum = Money.zero(portfolio.balance.currency)
        for (position in portfolio.positions) sum += position.result ?: return null
        return sum
    }

    /** Where [price] is on the way from the stop-loss (0) to the target (1). Null without a target. */
    fun progress(
        position: Position,
        price: BigDecimal,
    ): BigDecimal? {
        val target = position.takeProfit ?: return null
        val way = target - position.stopLoss
        if (way.signum() == 0) return null
        return (price - position.stopLoss)
            .divide(way, PROGRESS_SCALE, RoundingMode.HALF_UP)
            .coerceIn(BigDecimal.ZERO, BigDecimal.ONE)
    }

    private fun units(position: Position): BigDecimal = position.volume * position.instrument.contractSize
}
