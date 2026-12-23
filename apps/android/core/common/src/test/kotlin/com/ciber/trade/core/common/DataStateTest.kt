package com.ciber.trade.core.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class DataStateTest {
    @Test fun `a failure keeps the last known value`() {
        val failed: DataState<Int> = DataState.Failure(FailureReason.OFFLINE, lastKnown = 7)
        assertEquals(7, failed.valueOrNull)
        assertEquals(DataState.Failure(FailureReason.OFFLINE, "7"), failed.map { it.toString() })
    }

    @Test fun `loading and empty have no value`() {
        assertNull(DataState.Loading.valueOrNull)
        assertNull((DataState.Empty as DataState<Int>).valueOrNull)
    }

    @Test fun `an empty list is an empty state`() {
        assertEquals(DataState.Empty, DataState.Content(emptyList<Int>()).emptyWhenNoItems())
        assertEquals(DataState.Content(listOf(1)), DataState.Content(listOf(1)).emptyWhenNoItems())
    }
}
