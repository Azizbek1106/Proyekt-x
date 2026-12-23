package com.ciber.trade.core.domain.rule

import com.ciber.trade.core.domain.model.AutopilotMode

enum class LiveRequirement { SECOND_FACTOR, RISK_LIMITS, PAPER_PERIOD, STRATEGY_GATE, TRADE_ONLY_KEY }

sealed interface ModeChange {
    /** Takes effect at once: the new mode does less than the old one, or only informs. */
    data object Allowed : ModeChange

    /** The user has to read the limits and approve. */
    data object NeedsApproval : ModeChange

    data class Blocked(
        val missing: Set<LiveRequirement>,
        val unavailableInThisVersion: Boolean,
    ) : ModeChange
}

/** Which autopilot mode may follow which. The phone uses it to explain; the server decides. */
object AutopilotRule {
    /** Real money is not built. Turning this on needs a server that allows it, not only a new app. */
    const val LIVE_AVAILABLE = false

    fun change(
        from: AutopilotMode,
        to: AutopilotMode,
        met: Set<LiveRequirement>,
    ): ModeChange {
        if (to == AutopilotMode.LIVE) {
            val missing = LiveRequirement.entries.toSet() - met
            return if (!LIVE_AVAILABLE || missing.isNotEmpty()) {
                ModeChange.Blocked(missing, unavailableInThisVersion = !LIVE_AVAILABLE)
            } else {
                ModeChange.NeedsApproval
            }
        }
        val opensTrades = to == AutopilotMode.PAPER
        return if (opensTrades && from != AutopilotMode.PAPER) ModeChange.NeedsApproval else ModeChange.Allowed
    }
}
