package com.ciber.trade.core.domain.rule

import com.ciber.trade.core.domain.model.Estimate
import com.ciber.trade.core.domain.model.Verdict

/**
 * Turns an estimate into a verdict. The middle of the line belongs to waiting: as soon as the band of uncertainty
 * reaches into it, the answer is to wait, however far the best estimate leans to one side.
 */
object VerdictRule {
    const val SELL_BORDER = 0.34
    const val BUY_BORDER = 0.66

    fun verdict(estimate: Estimate): Verdict =
        when {
            estimate.low >= BUY_BORDER -> Verdict.BUY
            estimate.high <= SELL_BORDER -> Verdict.SELL
            else -> Verdict.WAIT
        }

    /** For the screen reader and the label beside the line. */
    fun isUncertain(estimate: Estimate): Boolean = estimate.uncertainty > LOW_UNCERTAINTY

    private const val LOW_UNCERTAINTY = 0.12
}
