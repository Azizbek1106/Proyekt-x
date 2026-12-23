package com.ciber.trade.core.common

import java.math.BigDecimal
import java.math.RoundingMode

/**
 * Writes prices, money and percentages the way each language does: "10 248,60" in Uzbek and Russian, "10,248.60" in
 * English. Works on [BigDecimal] only, so a value is never rounded by a floating-point step before it is shown.
 */
class ValueFormat(
    language: AppLanguage,
) {
    private val group: Char = if (language == AppLanguage.ENGLISH) ',' else NO_BREAK_SPACE
    private val decimal: Char = if (language == AppLanguage.ENGLISH) '.' else ','

    fun number(
        value: BigDecimal,
        digits: Int,
    ): String {
        val rounded = value.setScale(digits, RoundingMode.HALF_UP)
        val plain = rounded.abs().toPlainString()
        val whole = plain.substringBefore('.')
        val fraction = plain.substringAfter('.', "")
        val grouped = whole.reversed().chunked(3).joinToString(group.toString()).reversed()
        val sign = if (rounded.signum() < 0) MINUS.toString() else ""
        return sign + grouped + if (fraction.isEmpty()) "" else decimal + fraction
    }

    /** "+2.40", with a real minus sign and the sign before the currency. */
    fun money(
        value: BigDecimal,
        currency: String,
        signed: Boolean = false,
    ): String {
        val body = number(value.abs(), MONEY_DIGITS)
        val text = SYMBOLS[currency]?.let { it + body } ?: "$body$NO_BREAK_SPACE$currency"
        return sign(value.setScale(MONEY_DIGITS, RoundingMode.HALF_UP), signed) + text
    }

    fun percent(
        value: BigDecimal,
        signed: Boolean = true,
        digits: Int = 2,
    ): String {
        val rounded = value.setScale(digits, RoundingMode.HALF_UP)
        return sign(rounded, signed) + number(rounded.abs(), digits) + "%"
    }

    private fun sign(
        value: BigDecimal,
        signed: Boolean,
    ): String =
        when {
            value.signum() < 0 -> MINUS.toString()
            value.signum() > 0 && signed -> "+"
            else -> ""
        }

    private companion object {
        const val NO_BREAK_SPACE = '\u00A0'
        const val MINUS = '\u2212'
        const val MONEY_DIGITS = 2
        val SYMBOLS = mapOf("USD" to "$", "EUR" to "€", "GBP" to "£")
    }
}
