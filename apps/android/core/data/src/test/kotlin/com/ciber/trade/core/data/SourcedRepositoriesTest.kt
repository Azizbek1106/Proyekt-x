package com.ciber.trade.core.data

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.testing.FakeAnalysis
import com.ciber.trade.core.testing.FakeMarkets
import com.ciber.trade.core.testing.FakePortfolio
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SourcedRepositoriesTest {
    private val address = ServerAddress.orNull("my.server")!!
    private val server = MutableStateFlow<ServerAddress?>(null)
    private val remote = FakeMarkets(DataState.Failure(FailureReason.OFFLINE))
    private val connections = mutableListOf<ServerAddress>()
    private val markets = SourcedMarkets(server, FakeMarkets()) { connections += it; remote }

    @Test fun `choosing a server takes every sample price off the screen at once`() =
        runTest {
            val seen = mutableListOf<DataState<*>>()
            val screen = launch { markets.rows.collect { seen += it } }
            runCurrent()
            assertTrue(seen.last() is DataState.Content)
            seen.clear()
            server.value = address
            runCurrent()
            screen.cancel()
            assertEquals(listOf(DataState.Loading, DataState.Failure<Any>(FailureReason.OFFLINE)), seen)
        }

    @Test fun `all screens share one connection`() =
        runTest {
            server.value = address
            markets.rows.first()
            markets.rows.first()
            markets.refresh()
            assertEquals(listOf(address), connections)
            assertEquals(1, remote.refreshes)
        }

    @Test fun `with a server there is no sample portfolio and no sample analysis`() =
        runTest {
            val portfolio = SourcedPortfolio(server, FakePortfolio())
            val analysis = SourcedAnalysis(server, FakeAnalysis())
            assertTrue(portfolio.portfolio.first() is DataState.Content)
            assertTrue(analysis.latest(analysis.covered.first()).first() is DataState.Content)
            server.value = address
            assertEquals(DataState.Empty, portfolio.portfolio.first())
            assertEquals(DataState.Empty, analysis.latest(analysis.covered.first()).first())
        }
}
