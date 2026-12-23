package com.ciber.trade.feature.intelligence

import com.ciber.trade.core.common.DataState
import com.ciber.trade.core.common.FailureReason
import com.ciber.trade.core.common.valueOrNull
import com.ciber.trade.core.domain.model.AnalysisReport
import com.ciber.trade.core.domain.model.InstrumentId
import com.ciber.trade.core.domain.model.Verdict
import com.ciber.trade.core.sample.SampleData
import com.ciber.trade.core.testing.FakeAnalysis
import com.ciber.trade.core.testing.FakeMarkets
import com.ciber.trade.core.testing.MainDispatcherRule
import com.ciber.trade.core.testing.runScreenTest
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class IntelligenceViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val analysis = FakeAnalysis()

    private fun test(body: suspend TestScope.(IntelligenceViewModel) -> Unit) = runScreenTest({ IntelligenceViewModel(analysis, FakeMarkets()) }, { it.state }, body)

    @Test fun `offers every covered market by name`() =
        test { model ->
            assertEquals(listOf("ETH/USDT", "BTC/USDT"), model.state.value.choices.map { it.second })
        }

    @Test fun `each report is shown under its own market`() =
        test { model ->
            for (id in SampleData.covered) {
                model.select(id)
                runCurrent()
                assertEquals(id, model.state.value.selected)
                assertEquals(id, model.state.value.report.valueOrNull!!.instrument)
            }
        }

    @Test fun `a market without analysis cannot be chosen`() =
        test { model ->
            model.select(InstrumentId("NOPE"))
            runCurrent()
            assertEquals(SampleData.covered.first(), model.state.value.selected)
        }

    @Test fun `waiting is one of the sample verdicts`() =
        test { model ->
            val verdicts =
                SampleData.covered.map {
                    model.select(it)
                    runCurrent()
                    model.state.value.report.valueOrNull!!.verdict
                }
            assertTrue(Verdict.WAIT in verdicts)
        }

    @Test fun `a failure is passed on and can be retried`() =
        test { model ->
            val failure = DataState.Failure<AnalysisReport>(FailureReason.SERVER)
            analysis.reports.value = mapOf(SampleData.covered.first() to failure)
            runCurrent()
            assertEquals(failure, model.state.value.report)
            model.retry()
            runCurrent()
            assertEquals(1, analysis.refreshes)
        }
}
