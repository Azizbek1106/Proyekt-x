package com.ciber.trade.core.network

import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.ServerAddress
import kotlinx.serialization.DeserializationStrategy
import kotlinx.serialization.SerializationException
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import java.io.IOException

class HttpMarketApi(
    private val server: ServerAddress,
    private val transport: HttpTransport,
) : MarketApi {
    private val json = Json { ignoreUnknownKeys = true }

    override suspend fun source(): ApiResult<MarketSourceDto> = get(Endpoint.MARKET_SOURCE.url(), MarketSourceDto.serializer())

    override suspend fun instruments(): ApiResult<List<InstrumentDto>> = get(Endpoint.INSTRUMENTS.url(), ListSerializer(InstrumentDto.serializer()))

    override suspend fun candles(
        symbol: String,
        timeframe: String,
        limit: Int,
    ): ApiResult<CandlesDto> {
        require((symbol + timeframe).all { it.isLetterOrDigit() }) { "Unsafe query part" }
        return get(Endpoint.CANDLES.url() + "?symbol=$symbol&tf=$timeframe&limit=$limit", CandlesDto.serializer())
    }

    private suspend fun <T> get(
        path: String,
        type: DeserializationStrategy<T>,
    ): ApiResult<T> {
        val answer =
            try {
                transport.get(server.origin + path)
            } catch (e: IOException) {
                return ApiFailures.fromException(e)
            }
        if (answer.status != OK) return ApiFailures.fromStatus(answer.status, errorCode(answer.body))
        return try {
            ApiResult.Success(json.decodeFromString(type, answer.body))
        } catch (e: SerializationException) {
            // Something answers at this address, but it is not this server or not a version the app understands
            ApiResult.Failure(FailureReason.SERVER, "unreadable_answer")
        }
    }

    private fun errorCode(body: String): String? =
        try {
            json.decodeFromString(ApiErrorBody.serializer(), body).detail.code
        } catch (e: SerializationException) {
            null
        }

    private companion object {
        const val OK = 200
    }
}
