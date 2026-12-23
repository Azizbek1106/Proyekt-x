package com.ciber.trade.core.network

enum class HttpMethod { GET, POST, PUT, PATCH }

enum class Access {
    PUBLIC,
    SIGNED_IN,

    /** Roles owner and trader. */
    TRADER,

    /** A fresh second-factor code on a real-money account. */
    TRADER_STEP_UP,
    OWNER,
}

/**
 * The part of the server's API the phone app uses. Paths are those of apps/backend/app/api, under [API_PREFIX].
 * docs/ciber-trade/API_CONTRACT.md explains each one and lists what the server does not have yet.
 *
 * Placing an order (`POST /bot/order`) is left out on purpose: this version of the app cannot trade.
 */
enum class Endpoint(
    val method: HttpMethod,
    val path: String,
    val access: Access,
) {
    LOGIN(HttpMethod.POST, "/auth/login", Access.PUBLIC),
    REFRESH(HttpMethod.POST, "/auth/refresh", Access.PUBLIC),
    LOGOUT(HttpMethod.POST, "/auth/logout", Access.PUBLIC),
    SECOND_FACTOR(HttpMethod.POST, "/auth/2fa/verify", Access.SIGNED_IN),
    PROFILE(HttpMethod.GET, "/auth/me", Access.SIGNED_IN),
    UPDATE_PROFILE(HttpMethod.PATCH, "/auth/me", Access.SIGNED_IN),

    INSTRUMENTS(HttpMethod.GET, "/market/symbols", Access.PUBLIC),
    QUOTES(HttpMethod.GET, "/market/tickers", Access.PUBLIC),
    CANDLES(HttpMethod.GET, "/market/candles", Access.PUBLIC),

    /** Whether the prices above are real or simulated. Without this answer the app shows no price at all. */
    MARKET_SOURCE(HttpMethod.GET, "/market/source", Access.PUBLIC),

    ANALYSIS(HttpMethod.GET, "/analysis/{symbol}", Access.SIGNED_IN),
    STRATEGIES(HttpMethod.GET, "/bot/strategies", Access.SIGNED_IN),
    START_BACKTEST(HttpMethod.POST, "/backtest", Access.SIGNED_IN),
    BACKTEST(HttpMethod.GET, "/backtest/{job_id}", Access.SIGNED_IN),

    /** Account, open positions and engine state in one answer. */
    STATUS(HttpMethod.GET, "/bot/status", Access.SIGNED_IN),
    TRADES(HttpMethod.GET, "/trades", Access.SIGNED_IN),
    JOURNAL(HttpMethod.GET, "/journal", Access.SIGNED_IN),

    /** The risk officer's answer to an order that is not sent. */
    ORDER_PREVIEW(HttpMethod.POST, "/bot/preview", Access.SIGNED_IN),
    RISK(HttpMethod.GET, "/bot/risk", Access.SIGNED_IN),
    UPDATE_RISK(HttpMethod.PUT, "/bot/config", Access.TRADER_STEP_UP),
    BROKER_SETUP(HttpMethod.GET, "/bot/account-setup", Access.SIGNED_IN),
    EMERGENCY_STOP(HttpMethod.POST, "/bot/kill", Access.TRADER),
    AUDIT(HttpMethod.GET, "/admin/audit", Access.OWNER),
    ;

    /** Fills in `{name}` parts. Values are checked, so a symbol can never change the path. */
    fun url(vararg parts: Pair<String, String>): String {
        var result = path
        for ((name, value) in parts) {
            require("{$name}" in result) { "$this has no part $name" }
            require(value.isNotEmpty() && value.all { it.isLetterOrDigit() || it == '-' || it == '_' }) { "Unsafe path part: $name" }
            result = result.replace("{$name}", value)
        }
        require('{' !in result) { "$this needs more parts: $result" }
        return API_PREFIX + result
    }

    companion object {
        const val API_PREFIX = "/api/v1"
    }
}
