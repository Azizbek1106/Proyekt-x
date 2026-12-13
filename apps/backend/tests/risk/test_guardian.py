from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

from app.risk.guardian import EquityGuardian, GuardLimits, GuardState

T0 = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)  # Monday


def g() -> EquityGuardian:
    return EquityGuardian(GuardLimits(D(5), D(10), 3, 5, 60, 10))


def test_daily_loss_pauses_until_next_day() -> None:
    gd = g()
    gd.update_equity(T0, D(1000))
    assert gd.can_trade(T0)[0]
    ev = gd.update_equity(T0 + timedelta(hours=1), D(950))
    assert "daily_loss_limit" in ev
    assert gd.state(T0 + timedelta(hours=2)) is GuardState.PAUSED_DAILY
    assert not gd.can_trade(T0 + timedelta(hours=2))[0]
    nxt = T0 + timedelta(days=1)
    gd.update_equity(nxt, D(950))
    assert gd.can_trade(nxt)[0]


def test_daily_loss_just_below_limit_allowed() -> None:
    gd = g()
    gd.update_equity(T0, D(1000))
    gd.update_equity(T0, D("950.01"))
    assert gd.can_trade(T0)[0]


def test_weekly_loss_24h_cooldown() -> None:
    gd = g()
    gd.update_equity(T0, D(1000))
    for day, eq in enumerate([D(960), D(930), D(905)], start=1):  # each day < 5% but week > 9.5%
        gd.update_equity(T0 + timedelta(days=day), eq)
    ev = gd.update_equity(T0 + timedelta(days=3, hours=1), D(899))
    assert "weekly_loss_limit" in ev
    assert gd.state(T0 + timedelta(days=3, hours=2)) is GuardState.COOLDOWN_WEEKLY
    assert gd.state(T0 + timedelta(days=4, hours=2)) is GuardState.ACTIVE


def test_loss_streak_halves_then_pauses_then_restores() -> None:
    gd = g()
    gd.update_equity(T0, D(1000))
    for _ in range(2):
        gd.record_result(T0, D(-10))
    assert gd.risk_multiplier == 1
    assert "risk_halved" in gd.record_result(T0, D(-10))
    assert gd.risk_multiplier == D("0.5")
    gd.record_result(T0, D(-10))
    assert "loss_streak_pause" in gd.record_result(T0, D(-10))
    assert gd.state(T0 + timedelta(minutes=30)) is GuardState.COOLDOWN_STREAK
    assert gd.state(T0 + timedelta(minutes=61)) is GuardState.ACTIVE
    assert "risk_restored" in gd.record_result(T0, D(20))
    assert gd.risk_multiplier == 1


def test_kill_switch_latches() -> None:
    gd = g()
    gd.update_equity(T0, D(1000))
    gd.kill()
    later = T0 + timedelta(days=30)
    gd.update_equity(later, D(1000))
    assert gd.state(later) is GuardState.KILLED
    gd.rearm()
    assert gd.state(later) is GuardState.ACTIVE


def test_max_trades_per_day() -> None:
    gd = g()
    gd.update_equity(T0, D(1000))
    for _ in range(10):
        gd.record_open()
    assert gd.can_trade(T0) == (False, "max_trades_per_day")
    gd.update_equity(T0 + timedelta(days=1), D(1000))
    assert gd.can_trade(T0 + timedelta(days=1))[0]


def test_snapshot_roundtrip() -> None:
    gd = g()
    gd.update_equity(T0, D(1000))
    gd.record_result(T0, D(-5))
    gd.kill()
    g2 = g()
    g2.restore(gd.snapshot())
    assert g2.killed and g2.consecutive_losses == 1 and g2.day_start_equity == D(1000)
