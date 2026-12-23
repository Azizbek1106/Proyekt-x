package com.ciber.trade.feature.markets

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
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
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.CandleChart
import com.ciber.trade.core.designsystem.component.CandleShape
import com.ciber.trade.core.designsystem.component.CiberCard
import com.ciber.trade.core.designsystem.component.CiberIconButton
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.KeyValueRow
import com.ciber.trade.core.designsystem.component.PriceChange
import com.ciber.trade.core.designsystem.component.SectionTitle
import com.ciber.trade.core.designsystem.component.Segments
import com.ciber.trade.core.designsystem.component.SkeletonBlock
import com.ciber.trade.core.designsystem.component.StatusChip
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.rule.QuoteState
import com.ciber.trade.core.domain.usecase.QuotedMarket
import com.ciber.trade.core.ui.CiberScreen
import com.ciber.trade.core.ui.DataBlock
import com.ciber.trade.core.ui.EstimateScale
import com.ciber.trade.core.ui.LocalButtonVoice
import com.ciber.trade.core.ui.R
import com.ciber.trade.core.ui.ReportOrigin
import com.ciber.trade.core.ui.StateView
import com.ciber.trade.core.ui.ValueSkeleton
import com.ciber.trade.core.ui.VoiceCue
import com.ciber.trade.core.ui.format
import com.ciber.trade.core.ui.label
import com.ciber.trade.core.ui.toHeights
import com.ciber.trade.core.ui.tone
import com.ciber.trade.core.ui.words
import java.math.BigDecimal

@Composable
fun AssetRoute(
    viewModel: AssetViewModel,
    onBack: () -> Unit,
    openAnalysis: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    AssetScreen(state, onBack, openAnalysis, viewModel::show, viewModel::toggleWatched, viewModel::retry)
}

@Composable
fun AssetScreen(
    state: AssetState,
    onBack: () -> Unit,
    openAnalysis: () -> Unit,
    onTimeframe: (Timeframe) -> Unit,
    onToggleWatched: () -> Unit,
    onRetry: () -> Unit,
) {
    val market = state.market.valueOrNull
    val voice = LocalButtonVoice.current
    CiberScreen(
        title = market?.row?.instrument?.name.orEmpty(),
        tag = "screen-asset",
        onBack = onBack,
        isSample = market?.state is QuoteState.Sample,
        actions = {
            if (market != null) {
                CiberIconButton(
                    icon = CiberIcons.Star,
                    description = stringResource(if (state.isWatched) R.string.asset_unwatch else R.string.asset_watch),
                    onClick = {
                        voice.say(if (state.isWatched) VoiceCue.WATCH_REMOVED else VoiceCue.WATCH_ADDED)
                        onToggleWatched()
                    },
                    modifier = Modifier.testTag("watch"),
                    tint = if (state.isWatched) CiberTheme.colors.accent else CiberTheme.colors.textPrimary,
                )
            }
        },
    ) {
        DataBlock(
            state = state.market,
            onRetry = onRetry,
            loading = { ValueSkeleton() },
            empty = { StateView(CiberIcons.Search, stringResource(R.string.asset_missing_title), stringResource(R.string.asset_missing_text)) },
        ) { Quote(it) }
        if (market != null) {
            DataBlock(
                state = state.candles,
                onRetry = onRetry,
                loading = { SkeletonBlock(Modifier.fillMaxWidth().height(CHART_HEIGHT)) },
                empty = { StateView(CiberIcons.Markets, stringResource(R.string.chart_empty_title), stringResource(R.string.chart_empty_text)) },
            ) { Chart(it, market, state.timeframe) }
            Segments(Timeframe.entries.map { it to stringResource(it.label) }, state.timeframe, onTimeframe)
            DataBlock(state.report, onRetry, loading = { ValueSkeleton() }) { Analysis(it, openAnalysis) }
            Facts(market)
        }
    }
}

@Composable
private fun Quote(market: QuotedMarket) {
    val quote = market.row.quote
    val trusted = market.state is QuoteState.Live || market.state is QuoteState.Sample || market.state is QuoteState.MarketClosed
    Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs)) {
        CiberText(
            text = quote?.let { format.number(it.last, market.row.instrument.priceDigits) } ?: stringResource(R.string.value_unknown),
            style = CiberTheme.typography.valueHero,
            color = if (trusted) CiberTheme.colors.textPrimary else CiberTheme.colors.textSecondary,
        )
        Row(horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs), verticalAlignment = Alignment.CenterVertically) {
            quote?.changePercent?.takeIf { trusted }?.let { PriceChange(format.percent(it), it.signum()) }
            market.state.words()?.let { StatusChip(it, market.state.tone) }
        }
    }
}

@Composable
private fun Chart(
    candles: List<MarketCandle>,
    market: QuotedMarket,
    timeframe: Timeframe,
) {
    val digits = market.row.instrument.priceDigits
    val low = candles.minOf { it.low }
    val high = candles.maxOf { it.high }
    val description =
        stringResource(R.string.chart_spoken, market.row.instrument.name, stringResource(timeframe.label), format.number(low, digits), format.number(high, digits), format.number(candles.last().close, digits))
    Row(Modifier.fillMaxWidth().height(CHART_HEIGHT), horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs)) {
        CandleChart(candles.toShapes(low, high), description, Modifier.weight(1f).fillMaxHeight())
        // Highest and lowest price of the picture; the dashed line in it is the last price above
        Column(Modifier.fillMaxHeight(), verticalArrangement = Arrangement.SpaceBetween) {
            CiberText(format.number(high, digits), style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
            CiberText(format.number(low, digits), style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
        }
    }
}

private fun List<MarketCandle>.toShapes(
    low: BigDecimal,
    high: BigDecimal,
): List<CandleShape> {
    // The two ends fix the scale; they are dropped again after the conversion
    val heights = (listOf(low, high) + flatMap { listOf(it.open, it.high, it.low, it.close) }).toHeights().drop(2)
    return heights.chunked(4) { (o, h, l, c) -> CandleShape(o, h, l, c) }
}

@Composable
private fun Analysis(
    report: AnalysisReport,
    onOpen: () -> Unit,
) = CiberCard(Modifier.clip(CiberTheme.shapes.l).clickable(role = Role.Button, onClick = onOpen).testTag("asset-analysis")) {
    CiberText(stringResource(R.string.asset_analysis), style = CiberTheme.typography.titleItem)
    EstimateScale(report.estimate)
    ReportOrigin(report)
}

@Composable
private fun Facts(market: QuotedMarket) {
    val quote = market.row.quote ?: return
    val digits = market.row.instrument.priceDigits
    Column {
        SectionTitle(stringResource(R.string.asset_facts))
        KeyValueRow(stringResource(R.string.asset_bid), format.number(quote.bid, digits))
        KeyValueRow(stringResource(R.string.asset_ask), format.number(quote.ask, digits))
        quote.previousClose?.let { KeyValueRow(stringResource(R.string.asset_previous), format.number(it, digits)) }
        KeyValueRow(stringResource(R.string.asset_class), stringResource(market.row.instrument.assetClass.label))
    }
}

private val CHART_HEIGHT = 280.dp
