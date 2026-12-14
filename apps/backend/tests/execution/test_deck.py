from __future__ import annotations

import itertools

import pytest

from app.execution.deck import (
    ERRORS_FOR_FAULT,
    RECOVERY_CYCLES,
    TRANSITIONS,
    Deck,
    Event,
    IllegalTransition,
    State,
    next_state,
)


def clock() -> float:
    return 1_700_000_000.0


def started(autonomy: int = 2) -> Deck:
    d = Deck(clock=clock)
    d.autonomy = autonomy
    d.fire(Event.STARTED)
    return d


def test_transition_function_is_deterministic_and_total_over_its_table() -> None:
    for (state, event), _ in TRANSITIONS.items():
        for autonomy, pos in itertools.product((0, 1, 2), (False, True)):
            a = next_state(state, event, autonomy=autonomy, has_positions=pos)
            b = next_state(state, event, autonomy=autonomy, has_positions=pos)
            assert a is b and isinstance(a, State)


def test_illegal_transition_is_rejected_and_audited() -> None:
    with pytest.raises(IllegalTransition):
        next_state(State.STANDBY, Event.FILLED, autonomy=2, has_positions=False)
    d = started(0)
    assert d.state is State.STANDBY
    d.fire(Event.FILLED)
    assert d.state is State.STANDBY
    assert d.audit[-1]["code"] == "illegal_transition"


def test_autonomous_trade_path() -> None:
    d = started(2)
    assert d.state is State.SCANNING
    for ev, expect in [
        (Event.SETUP_FOUND, State.PROPOSING),
        (Event.REVIEW, State.RISK_REVIEW),
        (Event.RISK_APPROVED, State.EXECUTING),
    ]:
        assert d.fire(ev) is expect
    d.has_positions = True
    assert d.fire(Event.FILLED) is State.MONITORING
    d.has_positions = False
    assert d.fire(Event.SYNC) is State.SCANNING


def test_asks_first_waits_for_the_user_then_risk_reviews() -> None:
    d = started(1)
    d.fire(Event.SETUP_FOUND)
    assert d.fire(Event.NEEDS_APPROVAL) is State.AWAITING_APPROVAL
    assert d.fire(Event.REVIEW) is State.RISK_REVIEW  # user tapped "approve"
    assert d.fire(Event.RISK_REJECTED) is State.SCANNING  # risk agent still has the last word
    d.fire(Event.SETUP_FOUND)
    d.fire(Event.NEEDS_APPROVAL)
    assert d.fire(Event.APPROVAL_EXPIRED) is State.SCANNING


def test_analysis_only_never_proposes() -> None:
    d = started(0)
    assert d.state is State.STANDBY
    assert not d.try_fire(Event.SETUP_FOUND)
    assert d.state is State.STANDBY
    d.set_autonomy(2)
    assert d.state is State.SCANNING
    d.set_autonomy(0)
    assert d.state is State.STANDBY


def test_kill_switch_wins_from_every_state_and_needs_rearm() -> None:
    for s in State:
        d = Deck(clock=clock)
        d.state = s
        assert d.fire(Event.KILL) is State.HALTED
        assert not d.can_open()
    d = started(2)
    d.fire(Event.KILL)
    d.fire(Event.RECOVERED)  # not a way out of halted
    assert d.state is State.HALTED
    assert d.fire(Event.REARM) is State.STANDBY


def test_safe_mode_blocks_entries_and_recovers_from_transient_faults() -> None:
    d = started(2)
    d.cycle_ok(connected=True, data_fresh=False)
    assert d.state is State.SAFE_MODE and not d.can_open()
    assert d.fault is not None and d.fault["reason"] == "data_stale" and d.fault["auto_recover"]
    for _ in range(RECOVERY_CYCLES - 1):
        d.cycle_ok(connected=True, data_fresh=True)
        assert d.state is State.SAFE_MODE
    d.cycle_ok(connected=True, data_fresh=True)
    assert d.state is State.SCANNING and d.can_open() and d.fault is None
    codes = [e["code"] for e in d.audit]
    assert "safe_mode_on" in codes and "safe_mode_off" in codes


def test_repeated_engine_errors_need_a_manual_resume() -> None:
    d = started(2)
    for _ in range(ERRORS_FOR_FAULT - 1):
        d.cycle_failed("boom")
    assert d.state is State.SCANNING
    d.cycle_failed("boom")
    assert d.state is State.SAFE_MODE and d.fault and not d.fault["auto_recover"]
    for _ in range(RECOVERY_CYCLES * 3):
        d.cycle_ok(connected=True, data_fresh=True)
    assert d.state is State.SAFE_MODE  # still waiting for a person
    assert d.leave_safe_mode("user")
    assert d.state is State.SCANNING


def test_interrupted_review_settles_with_abort() -> None:
    d = started(2)
    d.fire(Event.SETUP_FOUND)
    d.fire(Event.REVIEW)
    assert d.try_fire(Event.ABORT)
    assert d.state is State.SCANNING
    assert not d.try_fire(Event.ABORT)  # nothing to settle in a calm state


def test_agent_status_and_audit_payload() -> None:
    d = started(1)
    d.agent("risk", "blocked", "rejected", audit=True, symbol="EURUSD", check="min_rr")
    out = d.to_dict()
    assert [a["id"] for a in out["agents"]] == ["analysis", "risk", "execution"]
    assert out["agents"][1]["status"] == "blocked"
    assert out["audit"][0]["code"] == "risk.rejected" and out["audit"][0]["level"] == "danger"
    assert out["state"] == "scanning" and out["can_open"] is True
