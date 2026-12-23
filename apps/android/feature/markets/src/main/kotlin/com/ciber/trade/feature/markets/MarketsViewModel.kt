package com.ciber.trade.feature.markets

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.emptyWhenNoItems
import com.ciber.trade.core.common.map
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.SettingsRepository
import com.ciber.trade.core.domain.usecase.MarketFilter
import com.ciber.trade.core.domain.usecase.QuotedMarket
import com.ciber.trade.core.domain.usecase.everySecond
import com.ciber.trade.core.domain.usecase.findMarkets
import com.ciber.trade.core.domain.usecase.quotedAt
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class MarketsState(
    val query: String = "",
    val filter: MarketFilter = MarketFilter.All,
    val markets: DataState<List<QuotedMarket>> = DataState.Loading,
    val isSample: Boolean = false,
)

class MarketsViewModel(
    private val markets: MarketRepository,
    settings: SettingsRepository,
    clock: Clock,
) : ViewModel() {
    private val query = MutableStateFlow("")
    private val filter = MutableStateFlow<MarketFilter>(MarketFilter.All)

    val state: StateFlow<MarketsState> =
        combine(
            markets.rows.onStart { emit(DataState.Loading) },
            settings.settings,
            query,
            filter,
            clock.everySecond(),
        ) { rows, choices, text, chosen, now ->
            MarketsState(
                query = text,
                filter = chosen,
                markets = rows.map { findMarkets(it, text, chosen, choices.watchlist).quotedAt(now) }.emptyWhenNoItems(),
                isSample = rows.valueOrNull.orEmpty().any { it.quote?.source?.kind == SourceKind.SAMPLE },
            )
        }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS), MarketsState())

    fun search(text: String) {
        query.value = text
    }

    fun choose(next: MarketFilter) {
        filter.value = next
    }

    fun retry() {
        viewModelScope.launch { markets.refresh() }
    }

    private companion object {
        const val KEEP_ALIVE_MILLIS = 5_000L
    }
}
