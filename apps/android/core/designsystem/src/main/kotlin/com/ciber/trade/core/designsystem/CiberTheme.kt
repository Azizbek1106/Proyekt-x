package com.ciber.trade.core.designsystem

import android.provider.Settings
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.platform.LocalContext

private val LocalColors = staticCompositionLocalOf { CiberColors.Dark }
private val LocalTypography = staticCompositionLocalOf { CiberTypography() }
private val LocalSpacing = staticCompositionLocalOf { CiberSpacing() }
private val LocalShapes = staticCompositionLocalOf { CiberShapes() }
private val LocalElevation = staticCompositionLocalOf { CiberElevation() }
private val LocalSizes = staticCompositionLocalOf { CiberSizes() }
private val LocalMotion = staticCompositionLocalOf { CiberMotion() }

object CiberTheme {
    val colors: CiberColors
        @Composable @ReadOnlyComposable
        get() = LocalColors.current
    val typography: CiberTypography
        @Composable @ReadOnlyComposable
        get() = LocalTypography.current
    val spacing: CiberSpacing
        @Composable @ReadOnlyComposable
        get() = LocalSpacing.current
    val shapes: CiberShapes
        @Composable @ReadOnlyComposable
        get() = LocalShapes.current
    val elevation: CiberElevation
        @Composable @ReadOnlyComposable
        get() = LocalElevation.current
    val sizes: CiberSizes
        @Composable @ReadOnlyComposable
        get() = LocalSizes.current
    val motion: CiberMotion
        @Composable @ReadOnlyComposable
        get() = LocalMotion.current
}

/** @param reduceMotion the choice made in the app; the phone's own "remove animations" setting is respected as well. */
@Composable
fun CiberTheme(
    dark: Boolean = isSystemInDarkTheme(),
    reduceMotion: Boolean = false,
    content: @Composable () -> Unit,
) {
    val colors = if (dark) CiberColors.Dark else CiberColors.Light
    val resolver = LocalContext.current.contentResolver
    val animationsOff = remember(resolver) { Settings.Global.getFloat(resolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f }
    // Material components (ripples, text selection, system dialogs) take the same colours
    val base = if (dark) darkColorScheme() else lightColorScheme()
    val material =
        base.copy(
            primary = colors.accent,
            onPrimary = colors.onAccent,
            background = colors.background,
            onBackground = colors.textPrimary,
            surface = colors.background,
            onSurface = colors.textPrimary,
            onSurfaceVariant = colors.textSecondary,
            outline = colors.border,
            error = colors.negative,
        )
    CompositionLocalProvider(
        LocalColors provides colors,
        LocalMotion provides if (reduceMotion || animationsOff) CiberMotion.Reduced else CiberMotion(),
    ) {
        MaterialTheme(colorScheme = material, content = content)
    }
}
