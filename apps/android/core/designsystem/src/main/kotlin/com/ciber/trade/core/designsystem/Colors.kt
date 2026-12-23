package com.ciber.trade.core.designsystem

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color

/** The colours as numbers, exactly as in the Figma variables. Kept apart from [Color] so tests can measure contrast. */
data class CiberPalette(
    val background: Long,
    val surface: Long,
    val surfaceElevated: Long,
    val textPrimary: Long,
    val textSecondary: Long,
    val border: Long,
    val accent: Long,
    val onAccent: Long,
    val accentSoft: Long,
    val positive: Long,
    val positiveSoft: Long,
    val negative: Long,
    val negativeSoft: Long,
    val warning: Long,
    val warningSoft: Long,
    val onWarning: Long,
) {
    companion object {
        val Dark =
            CiberPalette(
                background = 0xFF090B10,
                surface = 0xFF11151D,
                surfaceElevated = 0xFF171D27,
                textPrimary = 0xFFF5F7FA,
                textSecondary = 0xFF8993A4,
                border = 0xFF252D3A,
                accent = 0xFFA8B8FF,
                onAccent = 0xFF0D1330,
                accentSoft = 0xFF1D2338,
                positive = 0xFF35C98B,
                positiveSoft = 0xFF11281F,
                negative = 0xFFF16F78,
                negativeSoft = 0xFF2D181D,
                warning = 0xFFEAB96A,
                warningSoft = 0xFF2A2216,
                onWarning = 0xFF1C1405,
            )

        val Light =
            CiberPalette(
                background = 0xFFF4F6FA,
                surface = 0xFFFFFFFF,
                surfaceElevated = 0xFFEBEFF6,
                textPrimary = 0xFF0E131C,
                textSecondary = 0xFF566074,
                border = 0xFFD8DEE8,
                accent = 0xFF3F54C8,
                onAccent = 0xFFFFFFFF,
                accentSoft = 0xFFE6EAFC,
                positive = 0xFF0A7449,
                positiveSoft = 0xFFDDF2E8,
                negative = 0xFFBE2F3A,
                negativeSoft = 0xFFFBE4E6,
                warning = 0xFF855400,
                warningSoft = 0xFFF8ECD3,
                onWarning = 0xFFFFFFFF,
            )
    }
}

/**
 * Accent: the main action, the chosen item and AI. Positive and negative: results and direction only. Warning: things
 * to notice, and real money. Screens read these from [CiberTheme.colors] and never write a colour of their own.
 */
@Immutable
data class CiberColors(
    val background: Color,
    val surface: Color,
    val surfaceElevated: Color,
    val textPrimary: Color,
    val textSecondary: Color,
    val border: Color,
    val accent: Color,
    val onAccent: Color,
    val accentSoft: Color,
    val positive: Color,
    val positiveSoft: Color,
    val negative: Color,
    val negativeSoft: Color,
    val warning: Color,
    val warningSoft: Color,
    val onWarning: Color,
    val isDark: Boolean,
) {
    companion object {
        val Dark = from(CiberPalette.Dark, isDark = true)
        val Light = from(CiberPalette.Light, isDark = false)

        private fun from(
            p: CiberPalette,
            isDark: Boolean,
        ) = CiberColors(
            background = Color(p.background),
            surface = Color(p.surface),
            surfaceElevated = Color(p.surfaceElevated),
            textPrimary = Color(p.textPrimary),
            textSecondary = Color(p.textSecondary),
            border = Color(p.border),
            accent = Color(p.accent),
            onAccent = Color(p.onAccent),
            accentSoft = Color(p.accentSoft),
            positive = Color(p.positive),
            positiveSoft = Color(p.positiveSoft),
            negative = Color(p.negative),
            negativeSoft = Color(p.negativeSoft),
            warning = Color(p.warning),
            warningSoft = Color(p.warningSoft),
            onWarning = Color(p.onWarning),
            isDark = isDark,
        )
    }
}
