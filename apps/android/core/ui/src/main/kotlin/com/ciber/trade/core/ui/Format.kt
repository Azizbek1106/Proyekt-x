package com.ciber.trade.core.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.compositionLocalOf
import com.ciber.trade.core.common.AppLanguage
import com.ciber.trade.core.common.ValueFormat
import com.ciber.trade.core.domain.model.Money
import java.math.BigDecimal
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** The language of the texts on screen. Numbers follow it. */
val LocalAppLanguage = compositionLocalOf { AppLanguage.ENGLISH }

val format: ValueFormat
    @Composable @ReadOnlyComposable
    get() = FORMATS.getValue(LocalAppLanguage.current)

private val FORMATS = AppLanguage.entries.associateWith { ValueFormat(it) }

fun ValueFormat.money(
    value: Money,
    signed: Boolean = false,
): String = money(value.amount, value.currency, signed)

private val CLOCK = DateTimeFormatter.ofPattern("HH:mm")

/** Hours and minutes where the phone is. */
fun Instant.clockTime(zone: ZoneId = ZoneId.systemDefault()): String = CLOCK.format(atZone(zone))

/**
 * Heights from 0 to 1 for drawing. This is the only place where prices become Float: pixels need it, and nothing is ever
 * calculated from the result.
 */
fun List<BigDecimal>.toHeights(): List<Float> {
    val low = minOrNull() ?: return emptyList()
    val range = max() - low
    return if (range.signum() == 0) map { 0.5f } else map { ((it - low).toDouble() / range.toDouble()).toFloat() }
}
