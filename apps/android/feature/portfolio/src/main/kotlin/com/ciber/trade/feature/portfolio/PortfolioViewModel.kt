package com.ciber.trade.feature.portfolio

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.AccountKind
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.repository.PortfolioRepository
import com.ciber.trade.core.domain.repository.SettingsRepository
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class PortfolioState(
    val portfolio: DataState<Portfolio> = DataState.Loading,
    val hideBalance: Boolean = false,
) {
    val origin: SourceKind? get() = SourceKind.SAMPLE.takeIf { portfolio.valueOrNull?.kind == AccountKind.SAMPLE }
}

class PortfolioViewModel(
    private val portfolio: PortfolioRepository,
    settings: SettingsRepository,
) : ViewModel() {
    val state: StateFlow<PortfolioState> =
        combine(portfolio.portfolio.onStart { emit(DataState.Loading) }, settings.settings) { account, choices ->
            PortfolioState(account, choices.hideBalance)
        }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS), PortfolioState())

    fun retry() {
        viewModelScope.launch { portfolio.refresh() }
    }

    private companion object {
        const val KEEP_ALIVE_MILLIS = 5_000L
    }
}
