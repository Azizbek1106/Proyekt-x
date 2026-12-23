package com.ciber.trade.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.designsystem.CiberTheme

/** One [PRIMARY] button on a screen. [DANGER] is for stopping and deleting, never for selling. */
enum class ButtonStyle { PRIMARY, SECONDARY, GHOST, DANGER }

@Composable
fun CiberButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    style: ButtonStyle = ButtonStyle.PRIMARY,
    enabled: Boolean = true,
    icon: ImageVector? = null,
) {
    val colors = CiberTheme.colors
    val (container, content) =
        when {
            !enabled && style == ButtonStyle.GHOST -> Color.Transparent to colors.textSecondary
            !enabled -> colors.surfaceElevated to colors.textSecondary
            style == ButtonStyle.PRIMARY -> colors.accent to colors.onAccent
            style == ButtonStyle.SECONDARY -> colors.surfaceElevated to colors.textPrimary
            style == ButtonStyle.GHOST -> Color.Transparent to colors.accent
            else -> colors.negativeSoft to colors.negative
        }
    Row(
        modifier =
            modifier
                .defaultMinSize(minHeight = CiberTheme.sizes.button)
                .clip(CiberTheme.shapes.m)
                .background(container)
                .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
                .padding(horizontal = CiberTheme.spacing.l, vertical = CiberTheme.spacing.s)
                .alpha(if (enabled) 1f else DISABLED_ALPHA),
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) Icon(icon, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconMedium), tint = content)
        CiberText(text, style = CiberTheme.typography.button, color = content, align = TextAlign.Center)
    }
}

/** [description] says what happens when it is pressed. The touch target is 48 dp whatever the icon size. */
@Composable
fun CiberIconButton(
    icon: ImageVector,
    description: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    tint: Color = CiberTheme.colors.textPrimary,
) {
    Box(
        modifier =
            modifier
                .size(CiberTheme.sizes.touchTarget)
                .clip(CiberTheme.shapes.full)
                .clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Icon(icon, contentDescription = description, modifier = Modifier.size(CiberTheme.sizes.iconLarge), tint = tint)
    }
}

/** A quiet link such as "All" beside a title. */
@Composable
fun TextLink(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier =
            modifier
                .clip(CiberTheme.shapes.s)
                .clickable(role = Role.Button, onClick = onClick)
                .defaultMinSize(minHeight = CiberTheme.sizes.touchTarget)
                .padding(horizontal = 4.dp),
        contentAlignment = Alignment.Center,
    ) {
        CiberText(text, style = CiberTheme.typography.label, color = CiberTheme.colors.accent)
    }
}

private const val DISABLED_ALPHA = 0.7f
