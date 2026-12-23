package com.ciber.trade.core.designsystem.component

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.ciber.trade.core.designsystem.CiberTheme

/**
 * The signature of CIBER TRADE. The mark is the best estimate between selling (0) and buying (1); the band around it is
 * the uncertainty. When the band reaches between the two borders, the verdict is to wait.
 *
 * @param description the whole graphic in one sentence for the screen reader
 */
@Composable
fun VerdictScale(
    low: Float,
    centre: Float,
    high: Float,
    borders: ClosedFloatingPointRange<Float>,
    tone: Tone,
    labels: Triple<String, String, String>,
    description: String,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    val strong = tone.strong()
    Column(
        modifier = modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = description },
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Canvas(Modifier.fillMaxWidth().height(18.dp)) {
            val track = 6.dp.toPx()
            val top = (size.height - track) / 2
            val round = CornerRadius(track / 2)
            drawRoundRect(colors.surfaceElevated, Offset(0f, top), Size(size.width, track), round)
            for (border in listOf(borders.start, borders.endInclusive)) {
                val x = border * size.width
                drawLine(colors.textSecondary.copy(alpha = 0.5f), Offset(x, 3.dp.toPx()), Offset(x, size.height - 3.dp.toPx()), 1.dp.toPx())
            }
            drawRoundRect(strong.copy(alpha = 0.45f), Offset(low * size.width, top), Size((high - low) * size.width, track), round)
            val mark = 4.dp.toPx()
            val x = (centre * size.width - mark / 2).coerceIn(0f, size.width - mark)
            drawRoundRect(strong, Offset(x, 0f), Size(mark, size.height), CornerRadius(mark / 2))
        }
        Row(Modifier.fillMaxWidth()) {
            val (sell, wait, buy) = labels
            CiberText(sell, Modifier.weight(1f), CiberTheme.typography.caption, colors.textSecondary)
            CiberText(wait, Modifier.weight(1f), CiberTheme.typography.caption, colors.textSecondary, TextAlign.Center)
            CiberText(buy, Modifier.weight(1f), CiberTheme.typography.caption, colors.textSecondary, TextAlign.End)
        }
    }
}

/** A line without axes. [points] are heights from 0 (bottom) to 1 (top), oldest first. */
@Composable
fun TrendLine(
    points: List<Float>,
    color: Color,
    modifier: Modifier = Modifier,
    marksEnd: Boolean = false,
) {
    Canvas(modifier.clearAndSetSemantics {}) {
        if (points.size < 2) return@Canvas
        val width = (if (marksEnd) 2.dp else 1.5.dp).toPx()
        val inset = if (marksEnd) 5.dp.toPx() else width
        val step = (size.width - inset) / (points.size - 1)
        fun at(i: Int) = Offset(i * step, inset + (1 - points[i]) * (size.height - 2 * inset))
        val path = Path()
        points.indices.forEach { i -> if (i == 0) path.moveTo(at(0).x, at(0).y) else path.lineTo(at(i).x, at(i).y) }
        drawPath(path, color, style = Stroke(width, cap = StrokeCap.Round, join = StrokeJoin.Round))
        if (marksEnd) drawCircle(color, radius = 4.dp.toPx(), center = at(points.lastIndex))
    }
}

/** One candle in chart space: every value from 0 (bottom of the chart) to 1 (top). */
data class CandleShape(
    val open: Float,
    val high: Float,
    val low: Float,
    val close: Float,
)

/** Candles drawn on a canvas, no web view. The dashed line is the last price. */
@Composable
fun CandleChart(
    candles: List<CandleShape>,
    description: String,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    Canvas(modifier.fillMaxWidth().clearAndSetSemantics { contentDescription = description }) {
        for (i in 0..GRID_LINES) {
            val y = size.height * i / GRID_LINES
            drawLine(colors.border.copy(alpha = 0.55f), Offset(0f, y), Offset(size.width, y), 1.dp.toPx())
        }
        if (candles.isEmpty()) return@Canvas
        val slot = size.width / candles.size
        candles.forEachIndexed { i, candle -> drawCandle(candle, centre = (i + 0.5f) * slot, width = slot * 0.62f, colors.positive, colors.negative) }
        val last = (1 - candles.last().close) * size.height
        drawLine(
            colors.textSecondary,
            Offset(0f, last),
            Offset(size.width, last),
            1.dp.toPx(),
            pathEffect = PathEffect.dashPathEffect(floatArrayOf(3.dp.toPx(), 4.dp.toPx())),
        )
    }
}

private fun DrawScope.drawCandle(
    candle: CandleShape,
    centre: Float,
    width: Float,
    rising: Color,
    falling: Color,
) {
    fun y(value: Float) = (1 - value) * size.height
    val color = if (candle.close >= candle.open) rising else falling
    drawLine(color, Offset(centre, y(candle.high)), Offset(centre, y(candle.low)), 1.2.dp.toPx())
    val top = y(maxOf(candle.open, candle.close))
    val height = maxOf(y(minOf(candle.open, candle.close)) - top, 1.5.dp.toPx())
    drawRect(color, Offset(centre - width / 2, top), Size(width, height))
}

/** Parts of a whole side by side, such as rising and falling markets. Say the numbers in words next to it. */
@Composable
fun ShareBar(
    parts: List<Pair<Int, Tone>>,
    modifier: Modifier = Modifier,
) {
    val shown = parts.filter { it.first > 0 }.map { (amount, tone) -> amount to tone.strong() }
    Canvas(modifier.fillMaxWidth().height(8.dp).clearAndSetSemantics {}) {
        val gap = 2.dp.toPx()
        val total = shown.sumOf { it.first }
        var x = 0f
        for ((amount, color) in shown) {
            val width = (size.width - gap * (shown.size - 1)) * amount / total
            drawRoundRect(color, Offset(x, 0f), Size(width, size.height), CornerRadius(size.height / 2))
            x += width + gap
        }
    }
}

/** From the stop-loss (left) to the target (right): grey mark for the entry, coloured mark for the price now. */
@Composable
fun StopToTarget(
    entry: Float,
    now: Float,
    tone: Tone,
    description: String,
    modifier: Modifier = Modifier,
) {
    val colors = CiberTheme.colors
    val strong = tone.strong()
    Canvas(modifier.fillMaxWidth().height(20.dp).clearAndSetSemantics { contentDescription = description }) {
        val track = 6.dp.toPx()
        val top = (size.height - track) / 2
        drawRoundRect(colors.surfaceElevated, Offset(0f, top), Size(size.width, track), CornerRadius(track / 2))
        drawRect(strong.copy(alpha = 0.5f), Offset(minOf(entry, now) * size.width, top), Size(kotlin.math.abs(now - entry) * size.width, track))
        fun mark(
            at: Float,
            width: Float,
            inset: Float,
            color: Color,
        ) = drawRoundRect(
            color,
            Offset((at * size.width - width / 2).coerceIn(0f, size.width - width), inset),
            Size(width, size.height - 2 * inset),
            CornerRadius(width / 2),
        )
        mark(entry, 2.dp.toPx(), 3.dp.toPx(), colors.textSecondary)
        mark(now, 4.dp.toPx(), 0f, strong)
    }
}

private const val GRID_LINES = 4
