package com.ciber.trade.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.input.TextFieldLineLimits
import androidx.compose.foundation.text.input.TextFieldState
import androidx.compose.foundation.text.input.clearText
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme

/** One choice out of a few, all visible. Used for timeframes. */
@Composable
fun <T> Segments(
    options: List<Pair<T, String>>,
    selected: T,
    onSelect: (T) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    Row(
        modifier.fillMaxWidth().clip(CiberTheme.shapes.m).background(colors.surface).padding(4.dp).selectableGroup(),
    ) {
        for ((value, label) in options) {
            val isSelected = value == selected
            Box(
                modifier =
                    Modifier
                        .weight(1f)
                        .clip(CiberTheme.shapes.s)
                        .background(if (isSelected) colors.surfaceElevated else colors.surface)
                        .selectable(selected = isSelected, role = Role.RadioButton, onClick = { onSelect(value) })
                        .defaultMinSize(minHeight = 40.dp),
                contentAlignment = Alignment.Center,
            ) {
                CiberText(label, style = CiberTheme.typography.label, color = if (isSelected) colors.textPrimary else colors.textSecondary, align = TextAlign.Center)
            }
        }
    }
}

/** Filters in one line that scrolls sideways. */
@Composable
fun <T> FilterChips(
    options: List<Pair<T, String>>,
    selected: T,
    onSelect: (T) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    Row(
        modifier = modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).selectableGroup(),
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs),
    ) {
        for ((value, label) in options) {
            val isSelected = value == selected
            Box(
                modifier =
                    Modifier
                        .defaultMinSize(minHeight = CiberTheme.sizes.touchTarget)
                        .clip(CiberTheme.shapes.full)
                        .selectable(selected = isSelected, role = Role.RadioButton, onClick = { onSelect(value) }),
                contentAlignment = Alignment.Center,
            ) {
                CiberText(
                    text = label,
                    modifier =
                        Modifier
                            .clip(CiberTheme.shapes.full)
                            .background(if (isSelected) colors.accentSoft else colors.background)
                            .border(1.dp, if (isSelected) colors.accentSoft else colors.border, CiberTheme.shapes.full)
                            .padding(horizontal = 14.dp, vertical = 9.dp),
                    style = CiberTheme.typography.label,
                    color = if (isSelected) colors.accent else colors.textSecondary,
                )
            }
        }
    }
}

@Composable
fun SearchField(
    state: TextFieldState,
    hint: String,
    clearDescription: String,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    Row(
        modifier =
            modifier
                .fillMaxWidth()
                .clip(CiberTheme.shapes.m)
                .background(colors.surface)
                .defaultMinSize(minHeight = CiberTheme.sizes.touchTarget)
                .padding(start = CiberTheme.spacing.m),
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(CiberIcons.Search, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconMedium), tint = colors.textSecondary)
        Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
            if (state.text.isEmpty()) CiberText(hint, color = colors.textSecondary, maxLines = 1)
            BasicTextField(
                state = state,
                modifier = Modifier.fillMaxWidth().testTag("search").semantics { contentDescription = hint },
                textStyle = CiberTheme.typography.body.copy(color = colors.textPrimary),
                lineLimits = TextFieldLineLimits.SingleLine,
                cursorBrush = SolidColor(colors.accent),
            )
        }
        if (state.text.isNotEmpty()) CiberIconButton(CiberIcons.Close, clearDescription, onClick = { state.clearText() }, tint = colors.textSecondary)
    }
}

/** One line to type into, with its name above it. Meant for addresses: no autocorrection. */
@Composable
fun AddressField(
    state: TextFieldState,
    label: String,
    hint: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val colors = CiberTheme.colors
    Column(modifier, verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs)) {
        CiberText(label, style = CiberTheme.typography.label, color = colors.textSecondary)
        Box(
            Modifier
                .fillMaxWidth()
                .clip(CiberTheme.shapes.m)
                .background(colors.surface)
                .defaultMinSize(minHeight = CiberTheme.sizes.touchTarget)
                .padding(horizontal = CiberTheme.spacing.m),
            contentAlignment = Alignment.CenterStart,
        ) {
            if (state.text.isEmpty()) CiberText(hint, color = colors.textSecondary, maxLines = 1)
            BasicTextField(
                state = state,
                modifier = Modifier.fillMaxWidth().testTag("address").semantics { contentDescription = label },
                enabled = enabled,
                textStyle = CiberTheme.typography.body.copy(color = colors.textPrimary),
                keyboardOptions = KeyboardOptions(autoCorrectEnabled = false, keyboardType = KeyboardType.Uri),
                lineLimits = TextFieldLineLimits.SingleLine,
                cursorBrush = SolidColor(colors.accent),
            )
        }
    }
}

/** A link to another page, or a setting with its current value. */
@Composable
fun LinkRow(
    title: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
    subtitle: String? = null,
    value: String? = null,
) {
    RowFrame(modifier.clickable(role = Role.Button, onClick = onClick), icon, title, subtitle) {
        if (value != null) CiberText(value, color = CiberTheme.colors.textSecondary)
        Icon(CiberIcons.Chevron, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconMedium), tint = CiberTheme.colors.textSecondary)
    }
}

/** The whole row switches, so the target is as wide as the screen. */
@Composable
fun SwitchRow(
    title: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
    subtitle: String? = null,
) {
    val colors = CiberTheme.colors
    RowFrame(modifier.toggleable(value = checked, role = Role.Switch, onValueChange = onCheckedChange), icon, title, subtitle) {
        Box(
            modifier =
                Modifier
                    .size(width = 48.dp, height = 28.dp)
                    .clip(CiberTheme.shapes.full)
                    .background(if (checked) colors.accent else colors.surfaceElevated)
                    .border(1.dp, if (checked) colors.accent else colors.textSecondary, CiberTheme.shapes.full),
            contentAlignment = Alignment.CenterStart,
        ) {
            Box(
                Modifier
                    .offset(x = if (checked) 24.dp else 4.dp)
                    .size(20.dp)
                    .clip(CiberTheme.shapes.full)
                    .background(if (checked) colors.onAccent else colors.textSecondary),
            )
        }
    }
}

/** One of several choices, each explained in a line. */
@Composable
fun ChoiceCard(
    title: String,
    selected: Boolean,
    onSelect: () -> Unit,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
) {
    val colors = CiberTheme.colors
    Row(
        modifier =
            modifier
                .fillMaxWidth()
                .clip(CiberTheme.shapes.l)
                .background(if (selected) colors.accentSoft else colors.surface)
                .selectable(selected = selected, role = Role.RadioButton, onClick = onSelect)
                .padding(CiberTheme.spacing.l),
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            CiberText(title, style = CiberTheme.typography.titleItem)
            if (subtitle != null) CiberText(subtitle, style = CiberTheme.typography.caption, color = colors.textSecondary)
        }
        if (selected) Icon(CiberIcons.Check, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconLarge), tint = colors.accent)
    }
}

@Composable
private fun RowFrame(
    modifier: Modifier,
    icon: ImageVector?,
    title: String,
    subtitle: String?,
    trailing: @Composable () -> Unit,
) {
    Row(
        modifier = modifier.fillMaxWidth().defaultMinSize(minHeight = CiberTheme.sizes.row).padding(vertical = CiberTheme.spacing.xs),
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.m),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) Icon(icon, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconLarge), tint = CiberTheme.colors.textSecondary)
        Column(Modifier.weight(1f)) {
            CiberText(title, style = CiberTheme.typography.titleItem)
            if (subtitle != null) CiberText(subtitle, style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
        }
        trailing()
    }
}
