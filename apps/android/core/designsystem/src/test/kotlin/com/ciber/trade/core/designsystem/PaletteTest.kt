package com.ciber.trade.core.designsystem

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.pow

class PaletteTest {
    private fun luminance(color: Long): Double {
        fun channel(shift: Int): Double {
            val c = ((color shr shift) and 0xFF) / 255.0
            return if (c <= 0.04045) c / 12.92 else ((c + 0.055) / 1.055).pow(2.4)
        }
        return 0.2126 * channel(16) + 0.7152 * channel(8) + 0.0722 * channel(0)
    }

    private fun contrast(
        a: Long,
        b: Long,
    ): Double {
        val (light, dark) = listOf(luminance(a), luminance(b)).sortedDescending()
        return (light + 0.05) / (dark + 0.05)
    }

    /** WCAG 2.2 AA for text of any size. */
    @Test fun `every text pair reaches 4,5 to 1 in both themes`() {
        for ((name, p) in mapOf("dark" to CiberPalette.Dark, "light" to CiberPalette.Light)) {
            val pairs =
                listOf(p.background, p.surface, p.surfaceElevated).flatMap { bg ->
                    listOf(p.textPrimary, p.textSecondary, p.accent, p.positive, p.negative, p.warning).map { it to bg }
                } +
                    listOf(p.accent to p.accentSoft, p.positive to p.positiveSoft, p.negative to p.negativeSoft, p.warning to p.warningSoft) +
                    listOf(p.accentSoft, p.positiveSoft, p.negativeSoft, p.warningSoft).flatMap { listOf(p.textPrimary to it, p.textSecondary to it) } +
                    listOf(p.onAccent to p.accent, p.onWarning to p.warning)
            for ((text, background) in pairs) {
                val ratio = contrast(text, background)
                assertTrue("$name: ${text.toString(16)} on ${background.toString(16)} is %.2f".format(ratio), ratio >= 4.5)
            }
        }
    }

    @Test fun `the dark palette is the one from the brief`() {
        val dark = CiberPalette.Dark
        assertEquals(
            listOf(0xFF090B10, 0xFF11151D, 0xFF171D27, 0xFFF5F7FA, 0xFF8993A4, 0xFF252D3A, 0xFFA8B8FF, 0xFF35C98B, 0xFFF16F78, 0xFFEAB96A),
            listOf(dark.background, dark.surface, dark.surfaceElevated, dark.textPrimary, dark.textSecondary, dark.border, dark.accent, dark.positive, dark.negative, dark.warning),
        )
    }
}
