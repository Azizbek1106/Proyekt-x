"""Equity Guardian: daily/weekly loss limits, loss-streak throttling, cooldowns and the kill switch latch.

Rules
- Daily loss ≥ MAX_DAILY_LOSS_PCT of the UTC day's starting equity → paused until next UTC day.
- Weekly loss ≥ MAX_WEEKLY_LOSS_PCT of the ISO week's starting equity → 24h cooldown.
- LOSS_STREAK_HALVE consecutive losses → risk × 0.5 until the next winning trade.
- LOSS_STREAK_PAUSE consecutive losses → pause for LOSS_STREAK_PAUSE_MIN minutes.
- Kill switch latches: trading stays off until a human explicitly re-arms.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Any


class GuardState(StrEnum):
    ACTIVE = "active"
    PAUSED_DAILY = "paused_daily_loss"
    COOLDOWN_WEEKLY = "cooldown_weekly_loss"
    COOLDOWN_STREAK = "cooldown_loss_streak"
    KILLED = "killed"


@dataclass(slots=True)
class GuardLimits:
    max_daily_loss_pct: Decimal
    max_weekly_loss_pct: Decimal
    loss_streak_halve: int = 3
    loss_streak_pause: int = 5
    loss_streak_pause_min: int = 60
    max_trades_per_day: int = 10


@dataclass(slots=True)
class GuardSnapshot:
    day: str = ""
    day_start_equity: str = "0"
    week: str = ""
    week_start_equity: str = "0"
    consecutive_losses: int = 0
    trades_today: int = 0
    paused_until: str | None = None
    pause_reason: str | None = None
    killed: bool = False


class EquityGuardian:
    def __init__(self, limits: GuardLimits) -> None:
        self.limits = limits
        self.day = ""
        self.day_start_equity = Decimal(0)
        self.week = ""
        self.week_start_equity = Decimal(0)
        self.consecutive_losses = 0
        self.trades_today = 0
        self.paused_until: datetime | None = None
        self.pause_reason: GuardState | None = None
        self.killed = False
        self.last_equity = Decimal(0)

    # ── persistence ─────────────────────────────────
    def snapshot(self) -> dict[str, Any]:
        return asdict(
            GuardSnapshot(
                self.day,
                str(self.day_start_equity),
                self.week,
                str(self.week_start_equity),
                self.consecutive_losses,
                self.trades_today,
                self.paused_until.isoformat() if self.paused_until else None,
                self.pause_reason.value if self.pause_reason else None,
                self.killed,
            )
        )

    def restore(self, data: dict[str, Any]) -> None:
        s = GuardSnapshot(**data)
        self.day, self.week = s.day, s.week
        self.day_start_equity = Decimal(s.day_start_equity)
        self.week_start_equity = Decimal(s.week_start_equity)
        self.consecutive_losses, self.trades_today = s.consecutive_losses, s.trades_today
        self.paused_until = datetime.fromisoformat(s.paused_until) if s.paused_until else None
        self.pause_reason = GuardState(s.pause_reason) if s.pause_reason else None
        self.killed = s.killed

    # ── events ──────────────────────────────────────
    def update_equity(self, now: datetime, equity: Decimal) -> list[str]:
        """Roll day/week windows and check loss limits. Returns newly triggered event codes."""
        events: list[str] = []
        self.last_equity = equity
        day = now.strftime("%Y-%m-%d")
        iso = now.isocalendar()
        week = f"{iso.year}-W{iso.week:02d}"
        if day != self.day:
            self.day, self.day_start_equity, self.trades_today = day, equity, 0
            if self.pause_reason is GuardState.PAUSED_DAILY:
                self.paused_until, self.pause_reason = None, None
                events.append("daily_reset")
        if week != self.week:
            self.week, self.week_start_equity = week, equity
        if self.paused_until and now >= self.paused_until:
            self.paused_until, self.pause_reason = None, None
            events.append("cooldown_over")
        if self.pause_reason is None and self.day_start_equity > 0:
            day_loss = (self.day_start_equity - equity) / self.day_start_equity * 100
            if day_loss >= self.limits.max_daily_loss_pct:
                tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
                self._pause(GuardState.PAUSED_DAILY, tomorrow)
                events.append("daily_loss_limit")
        if self.pause_reason is None and self.week_start_equity > 0:
            week_loss = (self.week_start_equity - equity) / self.week_start_equity * 100
            if week_loss >= self.limits.max_weekly_loss_pct:
                self._pause(GuardState.COOLDOWN_WEEKLY, now + timedelta(hours=24))
                events.append("weekly_loss_limit")
        return events

    def record_open(self) -> None:
        self.trades_today += 1

    def record_result(self, now: datetime, profit: Decimal) -> list[str]:
        events: list[str] = []
        if profit < 0:
            self.consecutive_losses += 1
            if self.consecutive_losses == self.limits.loss_streak_halve:
                events.append("risk_halved")
            if self.consecutive_losses >= self.limits.loss_streak_pause and self.pause_reason is None:
                self._pause(
                    GuardState.COOLDOWN_STREAK, now + timedelta(minutes=self.limits.loss_streak_pause_min)
                )
                events.append("loss_streak_pause")
        elif profit > 0:
            if self.consecutive_losses >= self.limits.loss_streak_halve:
                events.append("risk_restored")
            self.consecutive_losses = 0
        return events

    def _pause(self, reason: GuardState, until: datetime) -> None:
        self.pause_reason, self.paused_until = reason, until

    def kill(self) -> None:
        self.killed = True

    def rearm(self) -> None:
        self.killed = False

    # ── queries ─────────────────────────────────────
    @property
    def risk_multiplier(self) -> Decimal:
        return Decimal("0.5") if self.consecutive_losses >= self.limits.loss_streak_halve else Decimal(1)

    def state(self, now: datetime) -> GuardState:
        if self.killed:
            return GuardState.KILLED
        if self.pause_reason and self.paused_until and now < self.paused_until:
            return self.pause_reason
        return GuardState.ACTIVE

    def can_trade(self, now: datetime) -> tuple[bool, str]:
        st = self.state(now)
        if st is not GuardState.ACTIVE:
            return False, st.value
        if self.trades_today >= self.limits.max_trades_per_day:
            return False, "max_trades_per_day"
        return True, "ok"

    def status(self, now: datetime) -> dict[str, Any]:
        day_pnl = self.last_equity - self.day_start_equity if self.day_start_equity else Decimal(0)
        day_pct = day_pnl / self.day_start_equity * 100 if self.day_start_equity else Decimal(0)
        return {
            "state": self.state(now).value,
            "paused_until": self.paused_until.isoformat()
            if self.paused_until and self.state(now) is not GuardState.ACTIVE
            else None,
            "consecutive_losses": self.consecutive_losses,
            "risk_multiplier": str(self.risk_multiplier),
            "trades_today": self.trades_today,
            "max_trades_per_day": self.limits.max_trades_per_day,
            "day_start_equity": str(self.day_start_equity),
            "day_pnl": str(day_pnl.quantize(Decimal("0.01"))),
            "day_pnl_pct": str(day_pct.quantize(Decimal("0.01"))),
            "daily_loss_limit_pct": str(self.limits.max_daily_loss_pct),
            "daily_loss_used_pct": str(max(Decimal(0), -day_pct).quantize(Decimal("0.01"))),
            "killed": self.killed,
        }
