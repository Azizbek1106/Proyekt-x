package com.ciber.trade.core.ui

import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics

/** Grey blocks say nothing to a screen reader, so the group says "Loading" once. */
internal fun Modifier.loadingDescription(text: String): Modifier = testTag("loading").semantics(mergeDescendants = true) { contentDescription = text }
