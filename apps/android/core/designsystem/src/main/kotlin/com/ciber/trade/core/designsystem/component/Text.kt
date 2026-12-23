package com.ciber.trade.core.designsystem.component

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import com.ciber.trade.core.designsystem.CiberTheme

@Composable
fun CiberText(
    text: String,
    modifier: Modifier = Modifier,
    style: TextStyle = CiberTheme.typography.body,
    color: Color = CiberTheme.colors.textPrimary,
    align: TextAlign? = null,
    maxLines: Int = Int.MAX_VALUE,
) {
    Text(text = text, modifier = modifier, color = color, textAlign = align, overflow = TextOverflow.Ellipsis, maxLines = maxLines, style = style)
}

/** A title the screen reader can jump to. */
@Composable
fun SectionTitle(
    text: String,
    modifier: Modifier = Modifier,
) = CiberText(text, modifier.semantics { heading() }, CiberTheme.typography.titleSection)
