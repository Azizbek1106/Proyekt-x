package com.ciber.trade.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme

/** The shape repeats the asset class, so the class can be seen without colour. */
enum class BadgeShape(
    internal val shape: Shape,
) {
    CRYPTO(RoundedCornerShape(percent = 50)),
    FOREX(RoundedCornerShape(12.dp)),
    METAL(RoundedCornerShape(2.dp)),
    INDEX(RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp)),
    STOCK(RoundedCornerShape(8.dp)),
}

enum class Tone { NEUTRAL, ACCENT, POSITIVE, NEGATIVE, WARNING }

@Composable
private fun Tone.soft(): Color =
    with(CiberTheme.colors) {
        when (this@soft) {
            Tone.NEUTRAL -> surfaceElevated
            Tone.ACCENT -> accentSoft
            Tone.POSITIVE -> positiveSoft
            Tone.NEGATIVE -> negativeSoft
            Tone.WARNING -> warningSoft
        }
    }

@Composable
fun Tone.strong(): Color =
    with(CiberTheme.colors) {
        when (this@strong) {
            Tone.NEUTRAL -> textSecondary
            Tone.ACCENT -> accent
            Tone.POSITIVE -> positive
            Tone.NEGATIVE -> negative
            Tone.WARNING -> warning
        }
    }

@Composable
fun CiberDivider(modifier: Modifier = Modifier) = Spacer(modifier.fillMaxWidth().height(1.dp).background(CiberTheme.colors.border))

@Composable
fun CiberCard(
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) = Column(
    modifier =
        modifier
            .fillMaxWidth()
            .clip(CiberTheme.shapes.l)
            .background(CiberTheme.colors.surface)
            .padding(CiberTheme.spacing.l),
    verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
    content = content,
)

/** A state in words. The tone only repeats it. */
@Composable
fun StatusChip(
    text: String,
    tone: Tone,
    modifier: Modifier = Modifier,
) {
    CiberText(
        text = text,
        modifier = modifier.clip(CiberTheme.shapes.full).background(tone.soft()).padding(horizontal = 12.dp, vertical = 5.dp),
        style = CiberTheme.typography.label,
        color = tone.strong(),
        maxLines = 1,
    )
}

/** What happened, and what it means for the user. */
@Composable
fun Banner(
    title: String,
    text: String,
    tone: Tone,
    modifier: Modifier = Modifier,
    icon: ImageVector = CiberIcons.Info,
) {
    Row(
        modifier =
            modifier
                .fillMaxWidth()
                .clip(CiberTheme.shapes.m)
                .background(tone.soft())
                .padding(CiberTheme.spacing.m)
                .semantics(mergeDescendants = true) {},
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
    ) {
        Icon(icon, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconMedium), tint = tone.strong())
        Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xxs)) {
            CiberText(title, style = CiberTheme.typography.label)
            CiberText(text, style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
        }
    }
}

@Composable
fun KeyValueRow(
    label: String,
    value: String,
    modifier: Modifier = Modifier,
    valueColor: Color = CiberTheme.colors.textPrimary,
) {
    Row(
        modifier = modifier.fillMaxWidth().padding(vertical = 5.dp).semantics(mergeDescendants = true) {},
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        CiberText(label, Modifier.weight(1f), color = CiberTheme.colors.textSecondary)
        CiberText(value, style = CiberTheme.typography.valueMedium, color = valueColor)
    }
}

@Composable
fun AssetBadge(
    code: String,
    kind: BadgeShape,
    modifier: Modifier = Modifier,
) {
    Box(
        // The market's name is read out beside it
        modifier = modifier.size(40.dp).clip(kind.shape).background(CiberTheme.colors.surfaceElevated).clearAndSetSemantics {},
        contentAlignment = Alignment.Center,
    ) {
        CiberText(code, style = CiberTheme.typography.caption, maxLines = 1)
    }
}

/** Direction as an arrow and a sign; the colour only repeats them. [direction] is negative, zero or positive. */
@Composable
fun PriceChange(
    text: String,
    direction: Int,
    modifier: Modifier = Modifier,
) {
    val tone = if (direction > 0) Tone.POSITIVE else if (direction < 0) Tone.NEGATIVE else Tone.NEUTRAL
    val icon = if (direction > 0) CiberIcons.Up else if (direction < 0) CiberIcons.Fall else CiberIcons.Minus
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(4.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconSmall), tint = tone.strong())
        CiberText(text, style = CiberTheme.typography.valueSmall, color = tone.strong())
    }
}

/** A grey block where content will be. It does not move and shows no percentage, because the app does not know one. */
@Composable
fun SkeletonBlock(
    modifier: Modifier = Modifier,
) = Spacer(modifier.defaultMinSize(minHeight = 12.dp).clip(CiberTheme.shapes.s).background(CiberTheme.colors.surfaceElevated))
