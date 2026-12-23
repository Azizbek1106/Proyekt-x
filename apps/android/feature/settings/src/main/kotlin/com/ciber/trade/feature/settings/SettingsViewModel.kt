package com.ciber.trade.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.ThemeChoice
import com.ciber.trade.core.domain.repository.SettingsRepository
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class SettingsViewModel(
    private val settings: SettingsRepository,
) : ViewModel() {
    val state: StateFlow<AppSettings> = settings.settings.stateIn(viewModelScope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS), AppSettings())

    fun chooseTheme(theme: ThemeChoice) = change { it.copy(theme = theme) }

    fun reduceMotion(on: Boolean) = change { it.copy(reduceMotion = on) }

    fun hideBalance(on: Boolean) = change { it.copy(hideBalance = on) }

    fun buttonVoice(on: Boolean) = change { it.copy(buttonVoice = on) }

    private fun change(edit: (AppSettings) -> AppSettings) {
        viewModelScope.launch { settings.update(edit) }
    }

    private companion object {
        const val KEEP_ALIVE_MILLIS = 5_000L
    }
}
