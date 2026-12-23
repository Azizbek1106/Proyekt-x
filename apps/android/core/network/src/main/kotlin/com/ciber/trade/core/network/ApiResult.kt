package com.ciber.trade.core.network

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import java.io.IOException

/** The server's error: `{"detail": {"code": "invalid_token", "params": {}}}`. */
@Serializable
data class ApiErrorBody(
    val detail: ApiErrorDetail,
)

@Serializable
data class ApiErrorDetail(
    val code: String,
    val params: Map<String, JsonElement> = emptyMap(),
)

sealed interface ApiResult<out T> {
    data class Success<out T>(
        val value: T,
    ) : ApiResult<T>

    data class Failure(
        val reason: FailureReason,
        /** The server's stable error code, when it sent one. */
        val code: String? = null,
    ) : ApiResult<Nothing>
}

object ApiFailures {
    private const val UNAUTHORIZED = 401
    private val SERVER_ERRORS = 500..599

    fun fromStatus(
        status: Int,
        code: String?,
    ): ApiResult.Failure =
        ApiResult.Failure(
            when {
                status == UNAUTHORIZED -> FailureReason.UNAUTHORIZED
                code == "broker_unavailable" -> FailureReason.BROKER_DISCONNECTED
                status in SERVER_ERRORS -> FailureReason.SERVER
                else -> FailureReason.UNKNOWN
            },
            code,
        )

    fun fromException(error: Exception): ApiResult.Failure =
        ApiResult.Failure(if (error is IOException) FailureReason.OFFLINE else FailureReason.UNKNOWN)
}

/** Keeps what the screen already shows when the new answer is a failure. */
fun <T> ApiResult<T>.toDataState(lastKnown: T? = null): DataState<T> =
    when (this) {
        is ApiResult.Success -> DataState.Content(value)
        is ApiResult.Failure -> DataState.Failure(reason, lastKnown)
    }
