package com.ciber.trade.core.testing

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest

/**
 * Runs [body] while something watches the state, as an open screen does. Afterwards the screen "closes", which also stops
 * the once-a-second clock behind it; left running, that clock would keep the test from ever ending.
 */
@OptIn(ExperimentalCoroutinesApi::class)
fun <M> runScreenTest(
    create: () -> M,
    state: (M) -> StateFlow<*>,
    body: suspend TestScope.(M) -> Unit,
) = runTest {
    val model = create()
    val screen = launch { state(model).collect {} }
    runCurrent()
    try {
        body(model)
    } finally {
        screen.cancel()
    }
}
