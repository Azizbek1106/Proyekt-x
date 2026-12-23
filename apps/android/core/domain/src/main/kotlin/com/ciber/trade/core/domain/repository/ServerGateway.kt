package com.ciber.trade.core.domain.repository

import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.ServerAddress

/** Asks a server who it is before the app starts to rely on it. */
fun interface ServerGateway {
    suspend fun check(address: ServerAddress): ServerCheck
}

sealed interface ServerCheck {
    /** @param source where this server's prices come from: a real exchange or its simulator */
    data class Reachable(
        val source: DataSource,
    ) : ServerCheck

    data class Failed(
        val reason: FailureReason,
    ) : ServerCheck
}
