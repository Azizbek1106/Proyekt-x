package com.ciber.trade.feature.markets

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.MarketCandle
import com.ciber.trade.core.domain.model.Timeframe
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.repository.MarketRepository
import com.ciber.trade.core.domain.repository.SettingsRepository
import com.ciber.trade.core.domain.usecase.QuotedMarket
import com.ciber.trade.core.domain.usecase.everySecond
import com.ciber.trade.core.domain.usecase.quotedAt
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class AssetState(
    val market: DataState<QuotedMarket> = DataState.Loading,
    val timeframe: Timeframe = Timeframe.H1,
    val candles: DataState<List<MarketCandle>> = DataState.Loading,
    val report: DataState<AnalysisReport> = DataState.Loading,
    val isWatched: Boolean = false,
)

@OptIn(ExperimentalCoroutinesApi::class)
class AssetViewModel(
    private val instrument: InstrumentId,
    private val markets: MarketRepository,
    private val analysis: AnalysisRepository,
    private val settings: SettingsRepository,
    clock: Clock,
) : ViewModel() {
    private val timeframe = MutableStateFlow(Timeframe.H1)

    /** The candles together with the timeframe they belong to, so a chart never carries the wrong label. */
    private val chart =
        timeframe.flatMapLatest { chosen ->
            combine(markets.candles(instrument, chosen).onStart { emit(DataState.Loading) }, MutableStateFlow(chosen)) { candles, tf -> tf to candles }
        }

    val state: StateFlow<AssetState> =
        combine(
            markets.rows.onStart { emit(DataState.Loading) },
            chart,
            analysis.latest(instrument).onStart { emit(DataState.Loading) },
            settings.settings,
            clock.everySecond(),
        ) { rows, (tf, candles), report, choices, now ->
            val market =
                when (rows) {
                    is DataState.Content -> rows.value.quotedAt(now).firstOrNull { it.row.instrument.id == instrument }?.let { DataState.Content(it) } ?: DataState.Empty
                    is DataState.Failure -> DataState.Failure(rows.reason, rows.lastKnown?.quotedAt(now)?.firstOrNull { it.row.instrument.id == instrument })
                    DataState.Loading -> DataState.Loading
                    DataState.Empty -> DataState.Empty
                }
            AssetState(market, tf, candles, report, instrument in choices.watchlist)
        }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS), AssetState())

    fun show(next: Timeframe) {
        timeframe.value = next
    }

    fun toggleWatched() {
        viewModelScope.launch { settings.update { it.copy(watchlist = it.watchlist.toggle(instrument)) } }
    }

    fun retry() {
        viewModelScope.launch {
            markets.refresh()
            analysis.refresh()
        }
    }

    private companion object {
        const val KEEP_ALIVE_MILLIS = 5_000L
    }
}
