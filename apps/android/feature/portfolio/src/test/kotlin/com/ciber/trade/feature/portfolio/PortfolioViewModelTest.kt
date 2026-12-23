package com.ciber.trade.feature.portfolio

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.domain.model.AppSettings
import com.ciber.trade.core.domain.model.SourceKind
import com.ciber.trade.core.testing.FakePortfolio
import com.ciber.trade.core.testing.InMemorySettings
import com.ciber.trade.core.testing.MainDispatcherRule
import com.ciber.trade.core.testing.runScreenTest
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class PortfolioViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    @Test fun `shows the sample account as sample and hides amounts when asked`() =
        runScreenTest({ PortfolioViewModel(FakePortfolio(), InMemorySettings(AppSettings(hideBalance = true))) }, { it.state }) { model ->
            assertEquals(SourceKind.SAMPLE, model.state.value.origin)
            assertTrue(model.state.value.hideBalance)
        }

    @Test fun `a broken connection to the broker is not hidden`() {
        val portfolio = FakePortfolio(DataState.Failure(FailureReason.BROKER_DISCONNECTED))
        runScreenTest({ PortfolioViewModel(portfolio, InMemorySettings()) }, { it.state }) { model ->
            assertEquals(DataState.Failure(FailureReason.BROKER_DISCONNECTED, null), model.state.value.portfolio)
            model.retry()
            runCurrent()
            assertEquals(1, portfolio.refreshes)
        }
    }
}
