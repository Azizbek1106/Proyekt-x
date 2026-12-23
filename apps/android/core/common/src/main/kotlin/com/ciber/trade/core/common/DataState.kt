package com.ciber.trade.core.common

/**
 * What a screen knows about one piece of data. A failure keeps the last value it had, so the screen can go on showing
 * it, clearly marked as old, instead of going blank.
 */
sealed interface DataState<out T> {
    data object Loading : DataState<Nothing>

    data object Empty : DataState<Nothing>

    data class Content<out T>(
        val value: T,
    ) : DataState<T>

    data class Failure<out T>(
        val reason: FailureReason,
        val lastKnown: T? = null,
    ) : DataState<T>
}

enum class FailureReason { OFFLINE, UNAUTHORIZED, SERVER, BROKER_DISCONNECTED, UNKNOWN }

/** The value to draw, whether it is current or only the last known one. */
val <T> DataState<T>.valueOrNull: T?
    get() =
        when (this) {
            is DataState.Content -> value
            is DataState.Failure -> lastKnown
            DataState.Loading, DataState.Empty -> null
        }

inline fun <T, R> DataState<T>.map(transform: (T) -> R): DataState<R> =
    when (this) {
        is DataState.Content -> DataState.Content(transform(value))
        is DataState.Failure -> DataState.Failure(reason, lastKnown?.let(transform))
        DataState.Loading -> DataState.Loading
        DataState.Empty -> DataState.Empty
    }

/** A list with nothing in it is an empty state, not content. */
fun <T> DataState<List<T>>.emptyWhenNoItems(): DataState<List<T>> =
    if (this is DataState.Content && value.isEmpty()) DataState.Empty else this
