package com.ciber.trade.core.network

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import java.math.BigDecimal

// Field names are the server's (apps/backend/app). Times are Unix seconds, UTC.

@Serializable
data class LoginRequest(
    val email: String,
    val password: String,
    @SerialName("totp_code") val totpCode: String? = null,
) {
    /** Passwords must not reach a log through toString(). */
    override fun toString(): String = "LoginRequest(email=***, password=***)"
}

@Serializable
data class SessionResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    val user: UserDto,
) {
    override fun toString(): String = "SessionResponse(user=${user.id})"
}

@Serializable
data class UserDto(
    val id: Long,
    val email: String,
    /** admin, trader or viewer */
    val role: String,
    val language: String,
    @SerialName("totp_enabled") val totpEnabled: Boolean,
)

@Serializable
data class InstrumentDto(
    val symbol: String,
    /** forex, metal, crypto or index */
    @SerialName("asset_class") val assetClass: String,
    val base: String,
    val quote: String,
    val digits: Int,
    @SerialName("contract_size") @Serializable(DecimalSerializer::class) val contractSize: BigDecimal,
    @SerialName("volume_step") @Serializable(DecimalSerializer::class) val volumeStep: BigDecimal,
    @SerialName("min_volume") @Serializable(DecimalSerializer::class) val minVolume: BigDecimal,
    val ticker: TickerDto? = null,
)

@Serializable
data class TickerDto(
    @Serializable(DecimalSerializer::class) val bid: BigDecimal,
    @Serializable(DecimalSerializer::class) val ask: BigDecimal,
    @Serializable(DecimalSerializer::class) val mid: BigDecimal,
    @SerialName("change_pct") @Serializable(DecimalSerializer::class) val changePercent: BigDecimal,
    val time: Long,
)

@Serializable
data class CandlesDto(
    val symbol: String,
    @SerialName("tf") val timeframe: String,
    val candles: List<CandleDto>,
)

@Serializable
data class CandleDto(
    val time: Long,
    @Serializable(DecimalSerializer::class) val open: BigDecimal,
    @Serializable(DecimalSerializer::class) val high: BigDecimal,
    @Serializable(DecimalSerializer::class) val low: BigDecimal,
    @Serializable(DecimalSerializer::class) val close: BigDecimal,
    @Serializable(DecimalSerializer::class) val volume: BigDecimal,
)

@Serializable
data class MarketSourceDto(
    val source: String,
    val simulated: Boolean,
    val connected: Boolean,
    val fresh: Boolean,
    val error: String? = null,
)
