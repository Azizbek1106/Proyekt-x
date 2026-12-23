package com.ciber.trade.feature.portfolio

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.AssetBadge
import com.ciber.trade.core.designsystem.component.CiberCard
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.KeyValueRow
import com.ciber.trade.core.designsystem.component.SectionTitle
import com.ciber.trade.core.designsystem.component.StopToTarget
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.designsystem.component.strong
import com.ciber.trade.core.domain.model.Money
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.Position
import com.ciber.trade.core.domain.model.TradeSide
import com.ciber.trade.core.domain.rule.PortfolioMath
import com.ciber.trade.core.ui.CiberScreen
import com.ciber.trade.core.ui.DataBlock
import com.ciber.trade.core.ui.R
import com.ciber.trade.core.ui.StateView
import com.ciber.trade.core.ui.badge
import com.ciber.trade.core.ui.format
import com.ciber.trade.core.ui.money

@Composable
fun PortfolioRoute(viewModel: PortfolioViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    PortfolioScreen(state, viewModel::retry)
}

@Composable
fun PortfolioScreen(
    state: PortfolioState,
    onRetry: () -> Unit,
) {
    CiberScreen(title = stringResource(R.string.nav_portfolio), tag = "screen-portfolio", origin = state.origin) {
        DataBlock(
            state = state.portfolio,
            onRetry = onRetry,
            empty = { StateView(CiberIcons.Portfolio, stringResource(R.string.portfolio_later_title), stringResource(R.string.portfolio_later_text)) },
        ) { portfolio ->
            Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.l)) {
                Summary(portfolio, state.hideBalance)
                SectionTitle(stringResource(R.string.portfolio_positions, portfolio.positions.size))
                if (portfolio.positions.isEmpty()) {
                    StateView(CiberIcons.Portfolio, stringResource(R.string.portfolio_empty_title), stringResource(R.string.portfolio_empty_text))
                }
                portfolio.positions.forEach { PositionCard(it) }
                if (portfolio.positions.isNotEmpty()) {
                    CiberText(stringResource(R.string.portfolio_track_hint), style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
                }
            }
        }
    }
}

@Composable
private fun Summary(
    portfolio: Portfolio,
    hidden: Boolean,
) {
    val unknown = stringResource(R.string.value_unknown)

    @Composable
    fun shown(
        value: Money?,
        signed: Boolean = false,
    ) = if (hidden) HIDDEN else value?.let { format.money(it, signed) } ?: unknown

    Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.m)) {
        Column {
            CiberText(stringResource(R.string.portfolio_equity), style = CiberTheme.typography.label, color = CiberTheme.colors.textSecondary)
            CiberText(shown(portfolio.equity), style = CiberTheme.typography.valueHero)
        }
        CiberCard {
            val risk = portfolio.openRisk
            val share = portfolio.equity?.let { risk.percentOf(it) }
            KeyValueRow(stringResource(R.string.portfolio_today), shown(portfolio.dayResult, signed = true), valueColor = portfolio.dayResult.tone().strong())
            KeyValueRow(stringResource(R.string.portfolio_open_result), shown(portfolio.openResult, signed = true), valueColor = portfolio.openResult.tone().strong())
            KeyValueRow(stringResource(R.string.portfolio_balance), shown(portfolio.balance))
            KeyValueRow(stringResource(R.string.portfolio_open_risk), if (share == null) shown(risk) else "${shown(risk)}, ${format.percent(share, signed = false)}")
        }
    }
}

@Composable
private fun PositionCard(position: Position) {
    val instrument = position.instrument
    val result = position.result
    val tone = result.tone()
    val side = stringResource(if (position.side == TradeSide.BUY) R.string.position_bought else R.string.position_sold)
    CiberCard(Modifier.testTag("position-${position.id}")) {
        Row(horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s), verticalAlignment = Alignment.CenterVertically) {
            AssetBadge(instrument.code, instrument.assetClass.badge)
            Column(Modifier.weight(1f)) {
                CiberText(instrument.name, style = CiberTheme.typography.titleItem)
                val volume = format.number(position.volume, position.volume.scale().coerceAtLeast(0))
                CiberText(stringResource(R.string.position_side_volume, side, volume), style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
            }
            CiberText(result?.let { format.money(it, signed = true) } ?: stringResource(R.string.value_unknown), style = CiberTheme.typography.valueMedium, color = tone.strong())
        }
        val stop = stringResource(R.string.position_stop, format.number(position.stopLoss, instrument.priceDigits))
        val target = position.takeProfit?.let { stringResource(R.string.position_target, format.number(it, instrument.priceDigits)) }
        val now = position.currentPrice?.let { PortfolioMath.progress(position, it) }
        val entry = PortfolioMath.progress(position, position.entryPrice)
        if (now != null && entry != null && target != null) {
            StopToTarget(entry.toFloat(), now.toFloat(), tone, stringResource(R.string.position_track_spoken, format.percent(now.movePointRight(2), signed = false, digits = 0)))
        }
        Row(Modifier.fillMaxWidth()) {
            CiberText(stop, Modifier.weight(1f), CiberTheme.typography.caption, CiberTheme.colors.textSecondary)
            CiberText(target ?: stringResource(R.string.position_no_target), Modifier.weight(1f), CiberTheme.typography.caption, CiberTheme.colors.textSecondary, TextAlign.End)
        }
    }
}

private fun Money?.tone(): Tone =
    when {
        this == null || amount.signum() == 0 -> Tone.NEUTRAL
        isNegative -> Tone.NEGATIVE
        else -> Tone.POSITIVE
    }

private const val HIDDEN = "••••••"
