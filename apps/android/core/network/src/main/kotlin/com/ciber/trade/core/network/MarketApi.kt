package com.ciber.trade.core.network

/** The public, read-only part of the server. Every function answers with [ApiResult] and never throws for a network error. */
interface MarketApi {
    suspend fun source(): ApiResult<MarketSourceDto>

    suspend fun instruments(): ApiResult<List<InstrumentDto>>

    suspend fun candles(
        symbol: String,
        timeframe: String,
        limit: Int,
    ): ApiResult<CandlesDto>
}
