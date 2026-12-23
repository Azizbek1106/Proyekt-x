package com.ciber.trade.core.network

/**
 * What the app may ask the server. The first real connection will implement it over HTTPS; until then the screens run on
 * core:sample and nothing here is called. Each function answers with [ApiResult] and never throws for a network error.
 */
interface CiberApi {
    suspend fun login(request: LoginRequest): ApiResult<SessionResponse>

    suspend fun profile(): ApiResult<UserDto>

    suspend fun instruments(): ApiResult<List<InstrumentDto>>

    suspend fun quotes(): ApiResult<Map<String, TickerDto>>

    suspend fun candles(
        symbol: String,
        timeframe: String,
        limit: Int,
    ): ApiResult<CandlesDto>

    suspend fun marketSource(): ApiResult<MarketSourceDto>
}
