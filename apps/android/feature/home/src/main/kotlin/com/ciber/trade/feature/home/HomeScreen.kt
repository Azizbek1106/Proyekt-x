package com.ciber.trade.feature.home

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.CiberCard
import com.ciber.trade.core.designsystem.component.CiberIconButton
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.PriceChange
import com.ciber.trade.core.designsystem.component.SectionTitle
import com.ciber.trade.core.designsystem.component.ShareBar
import com.ciber.trade.core.designsystem.component.TextLink
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.designsystem.component.TrendLine
import com.ciber.trade.core.domain.model.AccountKind
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.usecase.MarketBreadth
import com.ciber.trade.core.ui.CiberScreen
import com.ciber.trade.core.ui.DataBlock
import com.ciber.trade.core.ui.EstimateScale
import com.ciber.trade.core.ui.LocalAppLanguage
import com.ciber.trade.core.ui.LocalButtonVoice
import com.ciber.trade.core.ui.MarketListItem
import com.ciber.trade.core.ui.R
import com.ciber.trade.core.ui.ReportOrigin
import com.ciber.trade.core.ui.ShareWords
import com.ciber.trade.core.ui.StateView
import com.ciber.trade.core.ui.ValueSkeleton
import com.ciber.trade.core.ui.VoiceCue
import com.ciber.trade.core.ui.format
import com.ciber.trade.core.ui.money
import com.ciber.trade.core.ui.toHeights

class HomeActions(
    val openMarket: (InstrumentId) -> Unit,
    val openMarkets: () -> Unit,
    val openAnalysis: (InstrumentId) -> Unit,
)

@Composable
fun HomeRoute(
    viewModel: HomeViewModel,
    actions: HomeActions,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    HomeScreen(state, actions, onRetry = viewModel::retry, onToggleBalance = viewModel::toggleBalance)
}

@Composable
fun HomeScreen(
    state: HomeState,
    actions: HomeActions,
    onRetry: () -> Unit,
    onToggleBalance: () -> Unit,
) {
    CiberScreen(title = stringResource(R.string.nav_home), tag = "screen-home", isSample = state.isSample) {
        DataBlock(state.portfolio, onRetry, loading = { ValueSkeleton() }) { Balance(it, state.hideBalance, onToggleBalance) }
        DataBlock(state.insight, onRetry) { Insight(it, state.insightName, onOpen = { actions.openAnalysis(it.instrument) }) }
        Column {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                SectionTitle(stringResource(R.string.home_watchlist), Modifier.weight(1f))
                TextLink(stringResource(R.string.action_all), actions.openMarkets)
            }
            DataBlock(
                state = state.watchlist,
                onRetry = onRetry,
                empty = {
                    StateView(
                        icon = CiberIcons.Star,
                        title = stringResource(R.string.watchlist_empty_title),
                        text = stringResource(R.string.watchlist_empty_text),
                        action = stringResource(R.string.watchlist_empty_action),
                        onAction = actions.openMarkets,
                    )
                },
            ) { items -> Column { items.forEach { MarketListItem(it, onClick = { actions.openMarket(it.row.instrument.id) }) } } }
        }
        state.breadth?.takeIf { it.total > 0 }?.let { Breadth(it) }
    }
}

@Composable
private fun Balance(
    portfolio: Portfolio,
    hidden: Boolean,
    onToggle: () -> Unit,
) {
    val colors = CiberTheme.colors
    val voice = LocalButtonVoice.current
    val toggle = {
        voice.say(if (hidden) VoiceCue.AMOUNTS_SHOWN else VoiceCue.AMOUNTS_HIDDEN)
        onToggle()
    }
    val equity = portfolio.equity
    val day = portfolio.dayResult
    val dayPercent = day?.percentOf(portfolio.dayStartEquity)
    Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xxs)) {
        CiberText(stringResource(portfolio.kind.balanceLabel), style = CiberTheme.typography.label, color = colors.textSecondary)
        Row(verticalAlignment = Alignment.CenterVertically) {
            CiberText(
                text = if (hidden) HIDDEN else equity?.let { format.money(it) } ?: stringResource(R.string.value_unknown),
                modifier = Modifier.weight(1f).testTag("equity"),
                style = CiberTheme.typography.valueHero,
            )
            CiberIconButton(CiberIcons.Eye, stringResource(if (hidden) R.string.balance_show else R.string.balance_hide), toggle, tint = colors.textSecondary)
        }
        if (day != null && dayPercent != null) {
            Row(horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs), verticalAlignment = Alignment.CenterVertically) {
                PriceChange(format.percent(dayPercent), day.amount.signum())
                val amount = if (hidden) HIDDEN else format.money(day, signed = true)
                CiberText(stringResource(R.string.home_today, amount), style = CiberTheme.typography.valueSmall, color = colors.textSecondary)
            }
        }
        if (portfolio.performance.size > 1) {
            TrendLine(portfolio.performance.toHeights(), colors.accent, Modifier.fillMaxWidth().height(132.dp), marksEnd = true)
        }
    }
}

private val AccountKind.balanceLabel: Int
    get() =
        when (this) {
            AccountKind.SAMPLE -> R.string.home_value_sample
            AccountKind.PAPER -> R.string.home_value_paper
            AccountKind.LIVE -> R.string.home_value_live
        }

@Composable
private fun Insight(
    report: AnalysisReport,
    market: String,
    onOpen: () -> Unit,
) {
    CiberCard(Modifier.clip(CiberTheme.shapes.l).clickable(role = Role.Button, onClick = onOpen).testTag("insight")) {
        CiberText(stringResource(R.string.home_insight, market), style = CiberTheme.typography.titleItem)
        EstimateScale(report.estimate)
        CiberText(report.summary[LocalAppLanguage.current], color = CiberTheme.colors.textSecondary)
        ReportOrigin(report)
    }
}

@Composable
private fun Breadth(breadth: MarketBreadth) {
    Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
        SectionTitle(stringResource(R.string.home_breadth))
        ShareBar(listOf(breadth.rising to Tone.POSITIVE, breadth.unchanged to Tone.NEUTRAL, breadth.falling to Tone.NEGATIVE))
        ShareWords(
            stringResource(R.string.breadth_rising, breadth.rising),
            stringResource(R.string.breadth_unchanged, breadth.unchanged),
            stringResource(R.string.breadth_falling, breadth.falling),
        )
    }
}

private const val HIDDEN = "••••••"
