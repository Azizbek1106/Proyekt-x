package com.ciber.trade.core.designsystem

import androidx.compose.runtime.Immutable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.sp

private fun inter(weight: Int) =
    Font(R.font.inter_variable, FontWeight(weight), variationSettings = FontVariation.Settings(FontVariation.weight(weight)))

private val Inter = FontFamily(inter(400), inter(500), inter(600))

private fun style(
    size: TextUnit,
    line: TextUnit,
    weight: Int,
    spacing: TextUnit = 0.sp,
    tabular: Boolean = false,
) = TextStyle(
    fontFamily = Inter,
    fontWeight = FontWeight(weight),
    fontSize = size,
    lineHeight = line,
    letterSpacing = spacing,
    // Digits of equal width, so prices do not jump when they change and columns line up
    fontFeatureSettings = if (tabular) "tnum" else null,
)

/** The text styles of the Figma file. All sizes are in sp and follow the phone's font size. */
@Immutable
data class CiberTypography(
    val titleScreen: TextStyle = style(28.sp, 34.sp, 600, (-0.5).sp),
    val titleSection: TextStyle = style(18.sp, 24.sp, 600, (-0.2).sp),
    val titleItem: TextStyle = style(16.sp, 22.sp, 500, (-0.1).sp),
    val body: TextStyle = style(15.sp, 22.sp, 400),
    val button: TextStyle = style(16.sp, 22.sp, 600),
    val label: TextStyle = style(13.sp, 18.sp, 500),
    val caption: TextStyle = style(12.sp, 16.sp, 400),
    val valueHero: TextStyle = style(42.sp, 48.sp, 600, (-1.4).sp, tabular = true),
    val valueLarge: TextStyle = style(24.sp, 30.sp, 600, (-0.5).sp, tabular = true),
    val valueMedium: TextStyle = style(16.sp, 22.sp, 600, (-0.1).sp, tabular = true),
    val valueSmall: TextStyle = style(13.sp, 18.sp, 500, tabular = true),
)
