package com.ciber.trade.feature.intelligence

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.Banner
import com.ciber.trade.core.designsystem.component.CiberDivider
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.FilterChips
import com.ciber.trade.core.designsystem.component.SectionTitle
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.Verdict
import com.ciber.trade.core.ui.CiberScreen
import com.ciber.trade.core.ui.DataBlock
import com.ciber.trade.core.ui.EstimateScale
import com.ciber.trade.core.ui.EvidenceRow
import com.ciber.trade.core.ui.LocalAppLanguage
import com.ciber.trade.core.ui.R
import com.ciber.trade.core.ui.ReportOrigin
import com.ciber.trade.core.ui.StateView
import com.ciber.trade.core.ui.VotesBar

@Composable
fun IntelligenceRoute(viewModel: IntelligenceViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    IntelligenceScreen(state, viewModel::select, viewModel::retry)
}

@Composable
fun IntelligenceScreen(
    state: IntelligenceState,
    onSelect: (InstrumentId) -> Unit,
    onRetry: () -> Unit,
) {
    CiberScreen(title = stringResource(R.string.nav_ai), tag = "screen-ai", isSample = state.isSample) {
        state.selected?.let { FilterChips(state.choices, it, onSelect) }
        DataBlock(
            state = state.report,
            onRetry = onRetry,
            empty = { StateView(CiberIcons.Ai, stringResource(R.string.ai_empty_title), stringResource(R.string.ai_empty_text)) },
        ) { Report(it) }
    }
}

@Composable
private fun Report(report: AnalysisReport) {
    val language = LocalAppLanguage.current
    Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.l)) {
        Column(verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
            CiberText(stringResource(report.verdict.headline), Modifier.testTag("verdict"), CiberTheme.typography.titleScreen)
            EstimateScale(report.estimate)
            ReportOrigin(report)
            CiberText(report.summary[language], color = CiberTheme.colors.textSecondary)
        }
        VotesBar(report.votes)
        Column {
            SectionTitle(stringResource(R.string.ai_evidence))
            report.evidence.forEachIndexed { i, evidence ->
                if (i > 0) CiberDivider()
                EvidenceRow(evidence)
            }
        }
        Banner(stringResource(R.string.ai_invalidation), report.invalidation[language], Tone.WARNING, icon = CiberIcons.Alert)
        CiberText(stringResource(R.string.disclaimer_analysis), style = CiberTheme.typography.caption, color = CiberTheme.colors.textSecondary)
    }
}

private val Verdict.headline: Int
    get() =
        when (this) {
            Verdict.BUY -> R.string.ai_headline_buy
            Verdict.WAIT -> R.string.ai_headline_wait
            Verdict.SELL -> R.string.ai_headline_sell
        }
