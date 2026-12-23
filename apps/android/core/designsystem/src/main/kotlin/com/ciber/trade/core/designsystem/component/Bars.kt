package com.ciber.trade.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme

/** With [onBack] it is a child screen: smaller title and a back button. Without it, a main section. */
@Composable
fun CiberTopBar(
    title: String,
    modifier: Modifier = Modifier,
    onBack: (() -> Unit)? = null,
    backDescription: String = "",
    actions: @Composable RowScope.() -> Unit = {},
) {
    val spacing = CiberTheme.spacing
    Row(
        modifier =
            modifier
                .fillMaxWidth()
                .background(CiberTheme.colors.background)
                .statusBarsPadding()
                .defaultMinSize(minHeight = CiberTheme.sizes.row)
                .padding(start = if (onBack == null) spacing.l else spacing.xs, end = spacing.l),
        horizontalArrangement = Arrangement.spacedBy(spacing.xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (onBack != null) CiberIconButton(CiberIcons.Back, backDescription, onBack)
        CiberText(
            text = title,
            modifier = Modifier.weight(1f).semantics { heading() },
            style = if (onBack == null) CiberTheme.typography.titleScreen else CiberTheme.typography.titleSection,
            maxLines = 2,
        )
        actions()
    }
}

data class NavigationItem(
    val key: String,
    val label: String,
    val icon: ImageVector,
)

/** The five main sections. */
@Composable
fun CiberNavigationBar(
    items: List<NavigationItem>,
    selected: String,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    Column(modifier.fillMaxWidth().background(colors.background)) {
        CiberDivider()
        Row(Modifier.fillMaxWidth().selectableGroup().navigationBarsPadding().padding(horizontal = 8.dp)) {
            for (item in items) {
                val isSelected = item.key == selected
                Column(
                    modifier =
                        Modifier
                            .weight(1f)
                            .testTag("nav-${item.key}")
                            .clip(CiberTheme.shapes.m)
                            .selectable(selected = isSelected, role = Role.Tab, onClick = { onSelect(item.key) })
                            .padding(vertical = 8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Box(
                        modifier =
                            Modifier
                                .clip(CiberTheme.shapes.full)
                                .background(if (isSelected) colors.accentSoft else colors.background)
                                .padding(horizontal = 18.dp, vertical = 4.dp),
                    ) {
                        // The label below says the same, so the icon stays silent for the screen reader
                        Icon(item.icon, contentDescription = null, modifier = Modifier.size(24.dp), tint = if (isSelected) colors.accent else colors.textSecondary)
                    }
                    CiberText(
                        text = item.label,
                        style = CiberTheme.typography.caption,
                        color = if (isSelected) colors.textPrimary else colors.textSecondary,
                        align = TextAlign.Center,
                        maxLines = 1,
                    )
                }
            }
        }
    }
}
