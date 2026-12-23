package com.ciber.trade

import androidx.compose.ui.test.junit4.ComposeContentTestRule

/**
 * Lets a tap take full effect while the test holds the clock: frames, then the work they put on the main thread (view
 * models), then the frames that show its result. A few rounds cover a chain such as tap, page, data, picture.
 */
fun ComposeContentTestRule.settle() =
    repeat(4) {
        mainClock.advanceTimeBy(150)
        waitForIdle()
    }
