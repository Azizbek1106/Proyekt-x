package com.ciber.trade.feature.settings

import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.DataSource
import com.ciber.trade.core.domain.model.ServerAddress
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.domain.repository.ServerCheck
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.MainDispatcherRule
import com.ciber.trade.core.testing.runScreenTest
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ServerViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val settings = InMemorySettings()
    private val asked = mutableListOf<ServerAddress>()
    private var answer = CompletableDeferred<ServerCheck>()
    private val binance = DataSource("binance", SourceKind.LIVE)

    private fun test(body: suspend TestScope.(ServerViewModel) -> Unit) =
        runScreenTest({ ServerViewModel({ asked += it; answer.await() }, settings) }, { it.state }, body)

    private val saved get() = settings.settings.value.server

    @Test fun `a server that answers is saved`() =
        test { model ->
            model.connect("my.server")
            runCurrent()
            assertEquals(ServerStep.Checking, model.state.value.step)
            assertNull(saved)
            answer.complete(ServerCheck.Reachable(binance))
            runCurrent()
            assertEquals(ServerState(ServerAddress.orNull("my.server"), ServerStep.Found(binance)), model.state.value)
            assertEquals("https://my.server", saved?.origin)
        }

    @Test fun `a server that does not answer is not saved`() =
        test { model ->
            answer.complete(ServerCheck.Failed(FailureReason.OFFLINE))
            model.connect("my.server")
            runCurrent()
            assertEquals(ServerStep.Failed(FailureReason.OFFLINE), model.state.value.step)
            assertNull(saved)
        }

    @Test fun `a bad or unprotected address is never asked`() =
        test { model ->
            model.connect("http://my.server")
            runCurrent()
            assertEquals(ServerStep.NotSecure, model.state.value.step)
            model.connect("my server")
            runCurrent()
            assertEquals(ServerStep.NotAnAddress, model.state.value.step)
            assertEquals(emptyList<ServerAddress>(), asked)
        }

    @Test fun `disconnecting wins over an answer that is still on its way`() =
        test { model ->
            model.connect("my.server")
            runCurrent()
            model.disconnect()
            answer.complete(ServerCheck.Reachable(binance))
            runCurrent()
            assertEquals(ServerState(), model.state.value)
            assertNull(saved)
        }
}
