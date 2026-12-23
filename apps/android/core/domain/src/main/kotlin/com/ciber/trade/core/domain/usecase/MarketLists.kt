package com.ciber.trade.core.domain.usecase

import com.ciber.trade.core.domain.model.AssetClass
import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.model.Watchlist

sealed interface MarketFilter {
    data object Watched : MarketFilter

    data object All : MarketFilter

    data class Only(
        val assetClass: AssetClass,
    ) : MarketFilter
}

/** Finds by name, description or code. "ethusdt" finds "ETH/USDT". */
fun findMarkets(
    rows: List<MarketRow>,
    query: String,
    filter: MarketFilter,
    watchlist: Watchlist,
): List<MarketRow> {
    val wanted = query.searchKey()
    return rows.filter { row ->
        val inFilter =
            when (filter) {
                MarketFilter.All -> true
                MarketFilter.Watched -> row.instrument.id in watchlist
                is MarketFilter.Only -> row.instrument.assetClass == filter.assetClass
            }
        inFilter && (
            wanted.isEmpty() ||
                listOf(row.instrument.name, row.instrument.description, row.instrument.id.value).any { wanted in it.searchKey() }
        )
    }
}

private fun String.searchKey(): String = lowercase().filter { it.isLetterOrDigit() }

/** How many markets rise, stand still and fall. Markets without a known change are left out, not counted as still. */
data class MarketBreadth(
    val rising: Int,
    val unchanged: Int,
    val falling: Int,
) {
    val total: Int get() = rising + unchanged + falling

    companion object {
        fun of(rows: List<MarketRow>): MarketBreadth {
            val signs = rows.mapNotNull { it.quote?.changePercent?.signum() }
            return MarketBreadth(signs.count { it > 0 }, signs.count { it == 0 }, signs.count { it < 0 })
        }
    }
}
