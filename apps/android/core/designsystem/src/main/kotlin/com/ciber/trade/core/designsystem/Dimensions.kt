package com.ciber.trade.core.designsystem

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

@Immutable
data class CiberSpacing(
    val xxs: Dp = 4.dp,
    val xs: Dp = 8.dp,
    val s: Dp = 12.dp,
    val m: Dp = 16.dp,
    /** Also the margin at the edge of the screen. */
    val l: Dp = 20.dp,
    val xl: Dp = 24.dp,
    val xxl: Dp = 32.dp,
    val xxxl: Dp = 48.dp,
)

@Immutable
data class CiberShapes(
    /** The chosen part of a segmented control. */
    val s: Shape = RoundedCornerShape(8.dp),
    /** Buttons, fields, banners. */
    val m: Shape = RoundedCornerShape(12.dp),
    /** Cards. */
    val l: Shape = RoundedCornerShape(18.dp),
    /** Dialogs. */
    val xl: Shape = RoundedCornerShape(28.dp),
    /** Chips, switches. */
    val full: Shape = RoundedCornerShape(percent = 50),
)

/** In both themes a level is shown by the surface colour. Only things that float above the screen cast a shadow. */
@Immutable
data class CiberElevation(
    val flat: Dp = 0.dp,
    val overlay: Dp = 12.dp,
)

@Immutable
data class CiberSizes(
    val iconSmall: Dp = 16.dp,
    val iconMedium: Dp = 20.dp,
    val iconLarge: Dp = 24.dp,
    val touchTarget: Dp = 48.dp,
    val button: Dp = 52.dp,
    val row: Dp = 64.dp,
    /** Content does not grow wider than this on tablets and unfolded phones. */
    val contentMax: Dp = 560.dp,
)

/** Milliseconds. Everything becomes 0 when the user asks for less motion. */
@Immutable
data class CiberMotion(
    val quick: Int = 150,
    val screen: Int = 250,
) {
    val reduced: Boolean get() = screen == 0

    companion object {
        val Reduced = CiberMotion(quick = 0, screen = 0)
    }
}
