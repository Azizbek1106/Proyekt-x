package com.ciber.trade.core.network

import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.repository.ServerCheck
import com.ciber.trade.core.domain.repository.ServerGateway

class HttpServerGateway(
    private val transport: HttpTransport,
) : ServerGateway {
    override suspend fun check(address: ServerAddress): ServerCheck =
        when (val answer = HttpMarketApi(address, transport).source()) {
            is ApiResult.Success -> ServerCheck.Reachable(answer.value.toDomain())
            is ApiResult.Failure -> ServerCheck.Failed(answer.reason)
        }
}
