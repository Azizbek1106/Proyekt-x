package com.ciber.trade.core.domain.usecase

import com.ciber.trade.core.domain.model.MarketRow
import com.ciber.trade.core.domain.repository.Clock
import com.ciber.trade.core.domain.rule.Freshness
import com.ciber.trade.core.domain.rule.QuoteState
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import java.time.Instant

/** A market with the judgement about its price, made at one moment. */
data class QuotedMarket(
    val row: MarketRow,
    val state: QuoteState,
)

fun List<MarketRow>.quotedAt(now: Instant): List<QuotedMarket> =
    map { QuotedMarket(it, Freshness.stateOf(it.quote, it.instrument.assetClass, now)) }

/** The time now, then again every second: a price that stops arriving turns stale on screen by itself. */
fun Clock.everySecond(): Flow<Instant> =
    flow {
        while (true) {
            emit(now())
            delay(TICK_MILLIS)
        }
    }

private const val TICK_MILLIS = 1_000L
