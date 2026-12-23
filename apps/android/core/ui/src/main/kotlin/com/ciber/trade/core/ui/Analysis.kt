package com.ciber.trade.core.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.ShareBar
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.designsystem.component.VerdictScale
import com.ciber.trade.core.domain.model.AgentVotes
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.Estimate
import com.ciber.trade.core.domain.model.Evidence
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.rule.VerdictRule

@Composable
fun EstimateScale(
    estimate: Estimate,
    modifier: Modifier = Modifier,
) {
    val verdict = VerdictRule.verdict(estimate)
    val doubt = stringResource(if (VerdictRule.isUncertain(estimate)) R.string.uncertainty_high else R.string.uncertainty_low)
    VerdictScale(
        low = estimate.low.toFloat(),
        centre = estimate.centre.toFloat(),
        high = estimate.high.toFloat(),
        borders = VerdictRule.SELL_BORDER.toFloat()..VerdictRule.BUY_BORDER.toFloat(),
        tone = verdict.tone,
        labels = Triple(stringResource(R.string.verdict_sell), stringResource(R.string.verdict_wait), stringResource(R.string.verdict_buy)),
        description = stringResource(R.string.verdict_spoken, stringResource(verdict.label), doubt),
        modifier = modifier,
    )
}

/** When the analysis was made and from what. Shown with every verdict. */
@Composable
fun ReportOrigin(
    report: AnalysisReport,
    modifier: Modifier = Modifier,
) {
    val source = if (report.source.kind == SourceKind.SAMPLE) stringResource(R.string.source_sample) else report.source.name
    val text = stringResource(R.string.report_origin, report.createdAt.clockTime(), stringResource(report.timeframe.label), source)
    CiberText(text, modifier, CiberTheme.typography.caption, CiberTheme.colors.textSecondary)
}

@Composable
fun VotesBar(
    votes: AgentVotes,
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxWidth().semantics(mergeDescendants = true) {}, verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs)) {
        CiberText(stringResource(R.string.agents_title, votes.total), style = CiberTheme.typography.titleItem)
        ShareBar(listOf(votes.agree to Tone.POSITIVE, votes.neutral to Tone.NEUTRAL, votes.against to Tone.NEGATIVE))
        ShareWords(
            stringResource(R.string.agents_agree, votes.agree),
            stringResource(R.string.agents_neutral, votes.neutral),
            stringResource(R.string.agents_against, votes.against),
        )
    }
}

/** Three short texts under a [ShareBar], in the same order. */
@Composable
fun ShareWords(
    first: String,
    second: String,
    third: String,
) {
    val colors = CiberTheme.colors
    val style = CiberTheme.typography.caption
    Row(Modifier.fillMaxWidth()) {
        CiberText(first, Modifier.weight(1f), style, colors.positive)
        CiberText(second, Modifier.weight(1f), style, colors.textSecondary, TextAlign.Center)
        CiberText(third, Modifier.weight(1f), style, colors.negative, TextAlign.End)
    }
}

@Composable
fun EvidenceRow(
    evidence: Evidence,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    val language = LocalAppLanguage.current
    val description = stringResource(if (evidence.supports) R.string.evidence_for else R.string.evidence_against)
    Row(
        modifier = modifier.fillMaxWidth().padding(vertical = CiberTheme.spacing.s).semantics(mergeDescendants = true) {},
        horizontalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
    ) {
        Box(
            Modifier.size(28.dp).clip(CiberTheme.shapes.full).background(if (evidence.supports) colors.positiveSoft else colors.negativeSoft),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                if (evidence.supports) CiberIcons.Plus else CiberIcons.Minus,
                contentDescription = description,
                modifier = Modifier.size(CiberTheme.sizes.iconSmall),
                tint = if (evidence.supports) colors.positive else colors.negative,
            )
        }
        Column {
            CiberText(evidence.claim[language], style = CiberTheme.typography.titleItem)
            CiberText(evidence.detail[language], style = CiberTheme.typography.caption, color = colors.textSecondary)
        }
    }
}
