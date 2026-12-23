package com.ciber.trade.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.repository.ServerCheck
import com.ciber.trade.core.domain.repository.ServerGateway
import com.ciber.trade.core.domain.repository.SettingsRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

sealed interface ServerStep {
    data object Typing : ServerStep

    data object Checking : ServerStep

    data object NotAnAddress : ServerStep

    data object NotSecure : ServerStep

    data class Failed(
        val reason: FailureReason,
    ) : ServerStep

    /** It answered and is now in use. */
    data class Found(
        val source: DataSource,
    ) : ServerStep
}

data class ServerState(
    val connected: ServerAddress? = null,
    val step: ServerStep = ServerStep.Typing,
)

class ServerViewModel(
    private val gateway: ServerGateway,
    private val settings: SettingsRepository,
) : ViewModel() {
    private val step = MutableStateFlow<ServerStep>(ServerStep.Typing)
    private var check: Job? = null

    val state: StateFlow<ServerState> =
        combine(settings.settings, step) { choices, now -> ServerState(choices.server, now) }
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS), ServerState())

    /** The address is saved only after a CIBER TRADE server has answered there. */
    fun connect(text: String) {
        val address =
            when (val parsed = ServerAddress.parse(text)) {
                is ServerAddress.Parsed.Valid -> parsed.address
                ServerAddress.Parsed.NotSecure -> return show(ServerStep.NotSecure)
                ServerAddress.Parsed.NotAnAddress -> return show(ServerStep.NotAnAddress)
            }
        show(ServerStep.Checking)
        check =
            viewModelScope.launch {
                when (val answer = gateway.check(address)) {
                    is ServerCheck.Failed -> step.value = ServerStep.Failed(answer.reason)
                    is ServerCheck.Reachable -> {
                        settings.update { it.copy(server = address) }
                        step.value = ServerStep.Found(answer.source)
                    }
                }
            }
    }

    fun disconnect() {
        show(ServerStep.Typing)
        viewModelScope.launch { settings.update { it.copy(server = null) } }
    }

    /** A new step ends the check that is still running: its late answer must not undo what the user did since. */
    private fun show(next: ServerStep) {
        check?.cancel()
        step.value = next
    }

    private companion object {
        const val KEEP_ALIVE_MILLIS = 5_000L
    }
}
