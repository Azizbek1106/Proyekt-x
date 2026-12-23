package com.ciber.trade.core.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.Banner
import com.ciber.trade.core.designsystem.component.ButtonStyle
import com.ciber.trade.core.designsystem.component.CiberButton
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.CiberTopBar
import com.ciber.trade.core.designsystem.component.SkeletonBlock
import com.ciber.trade.core.designsystem.component.StatusChip
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.domain.model.SourceKind

/**
 * The frame of every scrolling screen. [origin] puts "sample data" or "simulated" beside the title, so that no number below
 * it is taken for a market price. The content stays readable on wide screens.
 */
@Composable
fun CiberScreen(
    title: String,
    tag: String,
    modifier: Modifier = Modifier,
    onBack: (() -> Unit)? = null,
    origin: SourceKind? = null,
    gap: Dp = CiberTheme.spacing.l,
    actions: @Composable RowScope.() -> Unit = {},
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(modifier.fillMaxSize().background(CiberTheme.colors.background).testTag(tag)) {
        ScreenTitle(title, onBack, origin, actions)
        Box(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), contentAlignment = Alignment.TopCenter) {
            Column(
                modifier =
                    Modifier
                        .widthIn(max = CiberTheme.sizes.contentMax)
                        .fillMaxWidth()
                        .padding(horizontal = CiberTheme.spacing.l)
                        .padding(top = CiberTheme.spacing.xs, bottom = CiberTheme.spacing.xxl),
                verticalArrangement = Arrangement.spacedBy(gap),
                content = content,
            )
        }
    }
}

@Composable
fun ScreenTitle(
    title: String,
    onBack: (() -> Unit)?,
    origin: SourceKind?,
    actions: @Composable RowScope.() -> Unit = {},
) {
    val voice = LocalButtonVoice.current
    val back = onBack?.let { leave -> { voice.say(VoiceCue.BACK); leave() } }
    CiberTopBar(title = title, onBack = back, backDescription = stringResource(R.string.action_back)) {
        when (origin) {
            SourceKind.SAMPLE -> StatusChip(stringResource(R.string.sample_data), Tone.ACCENT, Modifier.testTag("sample"))
            SourceKind.SIMULATED -> StatusChip(stringResource(R.string.quote_simulated), Tone.WARNING, Modifier.testTag("simulated"))
            SourceKind.LIVE, null -> Unit
        }
        actions()
    }
}

/**
 * Draws one piece of data in each of its states. With a last known value a failure keeps the content and adds a banner;
 * without one it explains itself and offers to try again.
 */
@Composable
fun <T> DataBlock(
    state: DataState<T>,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
    loading: @Composable () -> Unit = { ListSkeleton() },
    empty: (@Composable () -> Unit)? = null,
    content: @Composable (T) -> Unit,
) {
    // Nothing to show and nothing to say: no empty box either, which would leave a gap on the screen
    if (state == DataState.Empty && empty == null) return
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
        when (state) {
            DataState.Loading -> loading()
            DataState.Empty -> empty?.invoke()
            is DataState.Content -> content(state.value)
            is DataState.Failure -> {
                val known = state.lastKnown
                if (known == null) {
                    FailureView(state.reason, onRetry)
                } else {
                    val words = state.reason.words
                    Banner(stringResource(words.title), stringResource(R.string.failure_showing_old), Tone.WARNING, icon = state.reason.icon)
                    content(known)
                }
            }
        }
    }
}

private val FailureReason.icon: ImageVector
    get() =
        when (this) {
            FailureReason.OFFLINE -> CiberIcons.Offline
            FailureReason.BROKER_DISCONNECTED -> CiberIcons.Link
            FailureReason.UNAUTHORIZED -> CiberIcons.Lock
            FailureReason.SERVER, FailureReason.UNKNOWN -> CiberIcons.Alert
        }

@Composable
fun FailureView(
    reason: FailureReason,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val voice = LocalButtonVoice.current
    StateView(
        icon = reason.icon,
        title = stringResource(reason.words.title),
        text = stringResource(reason.words.text),
        action = stringResource(R.string.action_retry),
        onAction = {
            voice.say(VoiceCue.REFRESHING)
            onRetry()
        },
        modifier = modifier.testTag("failure"),
        tone = Tone.WARNING,
    )
}

/** An empty or failed place: what it is, why, and one thing to do next. */
@Composable
fun StateView(
    icon: ImageVector,
    title: String,
    text: String,
    modifier: Modifier = Modifier,
    action: String? = null,
    onAction: () -> Unit = {},
    tone: Tone = Tone.NEUTRAL,
) {
    Column(
        modifier = modifier.fillMaxWidth().padding(vertical = CiberTheme.spacing.xxl),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s),
    ) {
        Box(Modifier.size(56.dp).clip(CiberTheme.shapes.full).background(CiberTheme.colors.surfaceElevated), contentAlignment = Alignment.Center) {
            Icon(icon, contentDescription = null, modifier = Modifier.size(CiberTheme.sizes.iconLarge), tint = if (tone == Tone.WARNING) CiberTheme.colors.warning else CiberTheme.colors.textSecondary)
        }
        CiberText(title, style = CiberTheme.typography.titleSection, align = TextAlign.Center)
        CiberText(text, color = CiberTheme.colors.textSecondary, align = TextAlign.Center)
        if (action != null) CiberButton(action, onAction, style = ButtonStyle.SECONDARY)
    }
}

@Composable
fun ListSkeleton(rows: Int = 3) {
    val loading = stringResource(R.string.loading)
    Column(Modifier.loadingDescription(loading), verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
        repeat(rows) { SkeletonBlock(Modifier.fillMaxWidth().size(width = 372.dp, height = 56.dp)) }
    }
}

@Composable
fun ValueSkeleton() {
    val loading = stringResource(R.string.loading)
    Column(Modifier.loadingDescription(loading), verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.s)) {
        SkeletonBlock(Modifier.size(width = 140.dp, height = 14.dp))
        SkeletonBlock(Modifier.size(width = 220.dp, height = 44.dp))
        SkeletonBlock(Modifier.size(width = 120.dp, height = 14.dp))
    }
}
