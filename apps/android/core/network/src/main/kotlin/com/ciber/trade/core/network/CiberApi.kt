package com.ciber.trade.core.network

/** What the app will ask once somebody can sign in. Nothing implements it yet; [MarketApi] is the part that works. */
interface CiberApi : MarketApi {
    suspend fun login(request: LoginRequest): ApiResult<SessionResponse>

    suspend fun profile(): ApiResult<UserDto>
}
