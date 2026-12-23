package com.ciber.trade.core.domain.model

import java.math.BigDecimal
import java.math.RoundingMode

/**
 * An amount of money. Made from text or [BigDecimal] only: there is no way in from Double or Float, because they cannot
 * hold most decimal fractions exactly. Two amounts in different currencies never add up silently.
 */
class Money(
    amount: BigDecimal,
    val currency: String,
) : Comparable<Money> {
    val amount: BigDecimal = amount.stripTrailingZeros().let { if (it.scale() < 0) it.setScale(0) else it }

    init {
        require(currency.length in 3..5 && currency.all { it.isUpperCase() || it.isDigit() }) { "Not a currency code: $currency" }
    }

    val isNegative: Boolean get() = amount.signum() < 0

    operator fun plus(other: Money): Money = Money(amount + sameCurrency(other), currency)

    operator fun minus(other: Money): Money = Money(amount - sameCurrency(other), currency)

    operator fun unaryMinus(): Money = Money(amount.negate(), currency)

    operator fun times(factor: BigDecimal): Money = Money(amount * factor, currency)

    /** Rounded to whole cents. Used only where a value leaves the calculation. */
    fun rounded(mode: RoundingMode = RoundingMode.HALF_UP): Money = Money(amount.setScale(CENTS, mode), currency)

    /** This amount as a percentage of [whole]; null when there is nothing to compare with. */
    fun percentOf(whole: Money): BigDecimal? {
        val base = sameCurrency(whole)
        return if (base.signum() == 0) null else amount.multiply(HUNDRED).divide(base, PERCENT_SCALE, RoundingMode.HALF_UP)
    }

    override fun compareTo(other: Money): Int = amount.compareTo(sameCurrency(other))

    override fun equals(other: Any?): Boolean = other is Money && currency == other.currency && amount == other.amount

    override fun hashCode(): Int = 31 * amount.hashCode() + currency.hashCode()

    override fun toString(): String = "${amount.toPlainString()} $currency"

    private fun sameCurrency(other: Money): BigDecimal {
        require(currency == other.currency) { "Cannot combine $currency with ${other.currency} without a rate" }
        return other.amount
    }

    companion object {
        private const val CENTS = 2
        private const val PERCENT_SCALE = 6
        private val HUNDRED = BigDecimal(100)

        fun of(
            amount: String,
            currency: String,
        ): Money = Money(BigDecimal(amount), currency)

        fun zero(currency: String): Money = Money(BigDecimal.ZERO, currency)
    }
}
