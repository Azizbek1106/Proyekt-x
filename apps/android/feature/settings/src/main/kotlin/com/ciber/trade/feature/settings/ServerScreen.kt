package com.ciber.trade.feature.settings

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.AddressField
import com.ciber.trade.core.designsystem.component.Banner
import com.ciber.trade.core.designsystem.component.ButtonStyle
import com.ciber.trade.core.designsystem.component.CiberButton
import com.ciber.trade.core.designsystem.component.CiberText
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.ui.CiberScreen
import com.ciber.trade.core.ui.R

@Composable
fun ServerRoute(
    viewModel: ServerViewModel,
    onBack: () -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    ServerScreen(state, viewModel::connect, viewModel::disconnect, onBack)
}

@Composable
fun ServerScreen(
    state: ServerState,
    onConnect: (String) -> Unit,
    onDisconnect: () -> Unit,
    onBack: () -> Unit,
) {
    CiberScreen(stringResource(R.string.settings_server), tag = "screen-server", onBack = onBack) {
        val connected = state.connected
        if (connected == null) Connect(state.step, onConnect) else Connected(connected, state.step, onDisconnect)
    }
}

@Composable
private fun Connect(
    step: ServerStep,
    onConnect: (String) -> Unit,
) {
    val address = rememberTextFieldState()
    val checking = step == ServerStep.Checking
    CiberText(stringResource(R.string.server_intro), color = CiberTheme.colors.textSecondary)
    AddressField(address, stringResource(R.string.server_address), stringResource(R.string.server_address_hint), enabled = !checking)
    step.problem?.let { CiberText(stringResource(it), Modifier.testTag("server-problem"), color = CiberTheme.colors.warning) }
    CiberButton(
        text = stringResource(if (checking) R.string.server_checking else R.string.server_connect),
        onClick = { onConnect(address.text.toString()) },
        modifier = Modifier.fillMaxWidth().testTag("server-connect"),
        enabled = !checking,
    )
}

@Composable
private fun Connected(
    address: ServerAddress,
    step: ServerStep,
    onDisconnect: () -> Unit,
) {
    val source = (step as? ServerStep.Found)?.source
    val about =
        when (source?.kind) {
            SourceKind.LIVE -> stringResource(R.string.server_source_real, source.name)
            SourceKind.SIMULATED -> stringResource(R.string.server_source_simulated)
            SourceKind.SAMPLE, null -> null
        }
    Banner(stringResource(R.string.server_connected), address.host, Tone.POSITIVE, icon = CiberIcons.Check)
    if (about != null) CiberText(about, color = if (source?.kind == SourceKind.SIMULATED) CiberTheme.colors.warning else CiberTheme.colors.textPrimary)
    CiberText(stringResource(R.string.server_later), color = CiberTheme.colors.textSecondary)
    CiberButton(stringResource(R.string.server_disconnect), onDisconnect, Modifier.fillMaxWidth().testTag("server-disconnect"), ButtonStyle.SECONDARY)
}

private val ServerStep.problem: Int?
    get() =
        when (this) {
            ServerStep.NotAnAddress -> R.string.server_bad_address
            ServerStep.NotSecure -> R.string.server_not_secure
            is ServerStep.Failed -> if (reason == FailureReason.OFFLINE) R.string.server_no_answer else R.string.server_wrong_answer
            ServerStep.Typing, ServerStep.Checking, is ServerStep.Found -> null
        }
