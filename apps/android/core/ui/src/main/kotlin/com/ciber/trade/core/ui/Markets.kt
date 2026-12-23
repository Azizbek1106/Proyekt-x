package com.ciber.trade.core.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.AssetBadge
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.PriceChange
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.designsystem.component.TrendLine
import com.ciber.trade.core.designsystem.component.strong
import com.ciber.trade.core.domain.rule.QuoteState
import com.ciber.trade.core.domain.usecase.QuotedMarket

/** A price that cannot be trusted is grey, and says why where the change would be. */
@Composable
fun MarketListItem(
    item: QuotedMarket,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    val instrument = item.row.instrument
    val quote = item.row.quote
    val change = quote?.changePercent
    val direction = change?.signum() ?: 0
    val trusted = item.state is QuoteState.Live || item.state is QuoteState.Sample || item.state is QuoteState.MarketClosed
    Row(
        modifier =
            modifier
                .fillMaxWidth()
                .testTag("market-${instrument.id.value}")
                .clickable(role = Role.Button, onClick = onClick)
                .defaultMinSize(minHeight = CiberTheme.sizes.row)
                .padding(vertical = CiberTheme.spacing.xs),
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        AssetBadge(instrument.code, instrument.assetClass.badge)
        Column(Modifier.weight(1f)) {
            CiberText(instrument.name, style = CiberTheme.typography.titleItem, maxLines = 1)
            CiberText(instrument.description, style = CiberTheme.typography.caption, color = colors.textSecondary, maxLines = 1)
        }
        if (item.row.trail.size > 1) {
            val tone = if (direction > 0) Tone.POSITIVE else if (direction < 0) Tone.NEGATIVE else Tone.NEUTRAL
            TrendLine(item.row.trail.toHeights(), if (trusted) tone.strong() else colors.textSecondary, Modifier.size(width = 56.dp, height = 28.dp))
        }
        Column(horizontalAlignment = Alignment.End) {
            CiberText(
                text = quote?.let { format.number(it.last, instrument.priceDigits) } ?: "—",
                style = CiberTheme.typography.valueMedium,
                color = if (trusted) colors.textPrimary else colors.textSecondary,
            )
            if (trusted && change != null) {
                PriceChange(format.percent(change), direction)
            } else {
                item.state.words()?.let { CiberText(it, style = CiberTheme.typography.valueSmall, color = item.state.tone.strong()) }
            }
        }
    }
}
