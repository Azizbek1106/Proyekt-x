package com.ciber.trade.feature.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.emptyWhenNoItems
import com.ciber.trade.core.common.map
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.AccountKind
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.Portfolio
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.PortfolioRepository
import com.ciber.trade.core.domain.repository.SettingsRepository
import com.ciber.trade.core.domain.usecase.MarketBreadth
import com.ciber.trade.core.domain.usecase.QuotedMarket
import com.ciber.trade.core.domain.usecase.everySecond
import com.ciber.trade.core.domain.usecase.quotedAt
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class HomeState(
    val portfolio: DataState<Portfolio> = DataState.Loading,
    val watchlist: DataState<List<QuotedMarket>> = DataState.Loading,
    val breadth: MarketBreadth? = null,
    val insight: DataState<AnalysisReport> = DataState.Loading,
    val insightName: String = "",
    val hideBalance: Boolean = false,
) {
    /** The least real of what is on the screen: one made-up number is enough for the label. */
    val origin: SourceKind?
        get() {
            val prices = watchlist.valueOrNull.orEmpty().mapNotNull { it.row.quote?.source?.kind }
            return when {
                portfolio.valueOrNull?.kind == AccountKind.SAMPLE || SourceKind.SAMPLE in prices -> SourceKind.SAMPLE
                SourceKind.SIMULATED in prices -> SourceKind.SIMULATED
                else -> null
            }
        }
}

class HomeViewModel(
    private val markets: MarketRepository,
    private val portfolio: PortfolioRepository,
    private val analysis: AnalysisRepository,
    private val settings: SettingsRepository,
    clock: Clock,
) : ViewModel() {
    private val insightOf = analysis.covered.last()

    val state: StateFlow<HomeState> =
        combine(
            portfolio.portfolio.onStart { emit(DataState.Loading) },
            markets.rows.onStart { emit(DataState.Loading) },
            analysis.latest(insightOf).onStart { emit(DataState.Loading) },
            settings.settings,
            clock.everySecond(),
        ) { account, rows, report, choices, now ->
            HomeState(
                portfolio = account,
                // In the order the user put them
                watchlist = rows.map { all -> choices.watchlist.instruments.mapNotNull { id -> all.firstOrNull { it.instrument.id == id } }.quotedAt(now) }.emptyWhenNoItems(),
                breadth = rows.valueOrNull?.let(MarketBreadth::of),
                insight = report,
                insightName = rows.valueOrNull?.firstOrNull { it.instrument.id == insightOf }?.instrument?.name ?: insightOf.value,
                hideBalance = choices.hideBalance,
            )
        }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS), HomeState())

    fun retry() {
        viewModelScope.launch {
            portfolio.refresh()
            markets.refresh()
            analysis.refresh()
        }
    }

    fun toggleBalance() {
        viewModelScope.launch { settings.update { it.copy(hideBalance = !it.hideBalance) } }
    }

    private companion object {
        const val KEEP_ALIVE_MILLIS = 5_000L
    }
}
