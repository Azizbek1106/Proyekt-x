package com.ciber.trade.feature.markets

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.designsystem.CiberIcons
import com.ciber.trade.core.designsystem.CiberTheme
import com.ciber.trade.core.designsystem.component.Banner
import com.ciber.trade.core.designsystem.component.CiberDivider
import com.ciber.trade.core.designsystem.component.FilterChips
import com.ciber.trade.core.designsystem.component.SearchField
import com.ciber.trade.core.designsystem.component.Tone
import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.usecase.MarketFilter
import com.ciber.trade.core.ui.FailureView
import com.ciber.trade.core.ui.ListSkeleton
import com.ciber.trade.core.ui.MarketListItem
import com.ciber.trade.core.ui.R
import com.ciber.trade.core.ui.ScreenTitle
import com.ciber.trade.core.ui.StateView
import com.ciber.trade.core.ui.label
import com.ciber.trade.core.ui.words

@Composable
fun MarketsRoute(
    viewModel: MarketsViewModel,
    openMarket: (InstrumentId) -> Unit,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    MarketsScreen(state, viewModel::search, viewModel::choose, viewModel::retry, openMarket)
}

@Composable
fun MarketsScreen(
    state: MarketsState,
    onSearch: (String) -> Unit,
    onFilter: (MarketFilter) -> Unit,
    onRetry: () -> Unit,
    openMarket: (InstrumentId) -> Unit,
) {
    val field = rememberTextFieldState(state.query)
    LaunchedEffect(field) { snapshotFlow { field.text.toString() }.collect { onSearch(it) } }
    Column(
        Modifier.fillMaxSize().background(CiberTheme.colors.background).testTag("screen-markets"),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        ScreenTitle(stringResource(R.string.nav_markets), onBack = null, isSample = state.isSample)
        Column(
            Modifier.widthIn(max = CiberTheme.sizes.contentMax).padding(horizontal = CiberTheme.spacing.l),
            verticalArrangement = Arrangement.spacedBy(CiberTheme.spacing.xs),
        ) {
            SearchField(field, stringResource(R.string.markets_search), stringResource(R.string.markets_search_clear))
            FilterChips(filters(), state.filter, onFilter)
        }
        val shown = state.markets.valueOrNull.orEmpty()
        LazyColumn(
            modifier = Modifier.widthIn(max = CiberTheme.sizes.contentMax).fillMaxWidth(),
            contentPadding = PaddingValues(start = CiberTheme.spacing.l, end = CiberTheme.spacing.l, bottom = CiberTheme.spacing.xxl),
        ) {
            when (val markets = state.markets) {
                DataState.Loading -> item { ListSkeleton(rows = 7) }
                DataState.Empty -> item { NothingFound(state) }
                is DataState.Content -> Unit
                is DataState.Failure ->
                    item {
                        if (markets.lastKnown == null) {
                            FailureView(markets.reason, onRetry)
                        } else {
                            Banner(stringResource(markets.reason.words.title), stringResource(R.string.failure_showing_old), Tone.WARNING, icon = CiberIcons.Alert)
                        }
                    }
            }
            items(shown, key = { it.row.instrument.id.value }) { market ->
                MarketListItem(market, onClick = { openMarket(market.row.instrument.id) })
                CiberDivider()
            }
        }
    }
}

@Composable
private fun filters(): List<Pair<MarketFilter, String>> =
    listOf(MarketFilter.All to stringResource(R.string.markets_all), MarketFilter.Watched to stringResource(R.string.markets_watched)) +
        AssetClass.entries.map { MarketFilter.Only(it) to stringResource(it.label) }

@Composable
private fun NothingFound(state: MarketsState) {
    if (state.query.isBlank() && state.filter == MarketFilter.Watched) {
        StateView(CiberIcons.Star, stringResource(R.string.watchlist_empty_title), stringResource(R.string.watchlist_empty_text))
    } else {
        StateView(CiberIcons.Search, stringResource(R.string.markets_nothing_title), stringResource(R.string.markets_nothing_text))
    }
}
