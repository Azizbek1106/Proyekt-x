package com.ciber.trade.feature.intelligence

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.repository.AnalysisRepository
import com.ciber.trade.core.domain.repository.MarketRepository
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class IntelligenceState(
    val choices: List<Pair<InstrumentId, String>> = emptyList(),
    val selected: InstrumentId? = null,
    val report: DataState<AnalysisReport> = DataState.Loading,
) {
    val isSample: Boolean get() = report.valueOrNull?.source?.kind == SourceKind.SAMPLE
}

@OptIn(ExperimentalCoroutinesApi::class)
class IntelligenceViewModel(
    private val analysis: AnalysisRepository,
    markets: MarketRepository,
) : ViewModel() {
    private val selected = MutableStateFlow(analysis.covered.first())

    /** The report with the market it is about: a slow answer for one market is never shown under another one's name. */
    private val report =
        selected.flatMapLatest { id -> analysis.latest(id).onStart { emit(DataState.Loading) }.map { id to it } }

    val state: StateFlow<IntelligenceState> =
        combine(markets.rows.onStart { emit(DataState.Loading) }, report) { rows, (id, latest) ->
            val names = rows.valueOrNull.orEmpty().associate { it.instrument.id to it.instrument.name }
            IntelligenceState(analysis.covered.map { it to (names[it] ?: it.value) }, id, latest)
        }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(KEEP_ALIVE_MILLIS), IntelligenceState())

    fun select(id: InstrumentId) {
        if (id in analysis.covered) selected.value = id
    }

    fun retry() {
        viewModelScope.launch { analysis.refresh() }
    }

    private companion object {
        const val KEEP_ALIVE_MILLIS = 5_000L
    }
}
