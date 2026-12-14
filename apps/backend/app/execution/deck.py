"""Flight deck: the system's deterministic state machine, its three agents and the audit log.

Pure domain logic (no I/O): the engine fires events, the deck decides the next state from a fixed
transition table and answers one question for the engine — may a new position be opened right now?

Agents (each one is code that already exists; the deck tracks what they are doing):
  analysis  — `app.analysis` (indicators, 15-agent council, trader report): finds setups
  risk      — `app.risk` (RiskOfficer + EquityGuardian): approves or vetoes every order
  execution — engine order/position handling + broker adapter: places and manages orders

States:
  boot → standby (autonomy 0: analysis only) ⇄ scanning / monitoring (autonomy ≥ 1)
  scanning → proposing → awaiting_approval (autonomy 1) | risk_review → executing → back
  any → safe_mode on a fault (no new entries, open positions keep their stops and management)
  any → halted on the kill switch; halted → standby only by an explicit re-arm.

Safe mode exit (ADR-011): transient faults (data stale, broker disconnected) clear by themselves after
`RECOVERY_CYCLES` healthy cycles in a row; repeated engine errors need an explicit resume by the user.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class State(StrEnum):
    BOOT = "boot"
    STANDBY = "standby"
    SCANNING = "scanning"
    PROPOSING = "proposing"
    AWAITING_APPROVAL = "awaiting_approval"
    RISK_REVIEW = "risk_review"
    EXECUTING = "executing"
    MONITORING = "monitoring"
    SAFE_MODE = "safe_mode"
    HALTED = "halted"


class Event(StrEnum):
    STARTED = "started"
    AUTONOMY_ON = "autonomy_on"
    AUTONOMY_OFF = "autonomy_off"
    SYNC = "sync"  # cycle heartbeat: scanning ⇄ monitoring follows the open positions
    SETUP_FOUND = "setup_found"
    NEEDS_APPROVAL = "needs_approval"
    APPROVAL_EXPIRED = "approval_expired"
    REVIEW = "review"
    RISK_APPROVED = "risk_approved"
    RISK_REJECTED = "risk_rejected"
    FILLED = "filled"
    ORDER_FAILED = "order_failed"
    FAULT = "fault"
    RECOVERED = "recovered"
    ABORT = "abort"  # a review/execution was cut short (exception): settle back at the next cycle
    KILL = "kill"
    REARM = "rearm"


RESUME = "resume"  # pseudo-target: standby / scanning / monitoring, decided by autonomy and positions
_ACTIVE = (State.STANDBY, State.SCANNING, State.MONITORING, State.PROPOSING, State.AWAITING_APPROVAL)

TRANSITIONS: dict[tuple[State, Event], State | str] = {
    (State.BOOT, Event.STARTED): RESUME,
    (State.STANDBY, Event.AUTONOMY_ON): RESUME,
    (State.SCANNING, Event.SYNC): RESUME,
    (State.MONITORING, Event.SYNC): RESUME,
    (State.STANDBY, Event.SYNC): RESUME,
    (State.SCANNING, Event.SETUP_FOUND): State.PROPOSING,
    (State.MONITORING, Event.SETUP_FOUND): State.PROPOSING,
    (State.PROPOSING, Event.NEEDS_APPROVAL): State.AWAITING_APPROVAL,
    (State.PROPOSING, Event.REVIEW): State.RISK_REVIEW,
    (State.AWAITING_APPROVAL, Event.APPROVAL_EXPIRED): RESUME,
    (State.AWAITING_APPROVAL, Event.SETUP_FOUND): State.AWAITING_APPROVAL,
    (State.RISK_REVIEW, Event.RISK_APPROVED): State.EXECUTING,
    (State.RISK_REVIEW, Event.RISK_REJECTED): RESUME,
    (State.EXECUTING, Event.FILLED): RESUME,
    (State.EXECUTING, Event.ORDER_FAILED): RESUME,
    (State.SAFE_MODE, Event.RECOVERED): RESUME,
    (State.HALTED, Event.REARM): State.STANDBY,
    (State.PROPOSING, Event.ABORT): RESUME,
    (State.RISK_REVIEW, Event.ABORT): RESUME,
    (State.EXECUTING, Event.ABORT): RESUME,
}
# a manual order (or an approval) can be reviewed from any calm state
for _s in _ACTIVE:
    TRANSITIONS[(_s, Event.REVIEW)] = State.RISK_REVIEW
for _s in (State.SCANNING, State.MONITORING, State.PROPOSING, State.AWAITING_APPROVAL):
    TRANSITIONS[(_s, Event.AUTONOMY_OFF)] = State.STANDBY
# faults and the kill switch reach every state (the kill switch wins over everything)
for _s in State:
    if _s not in (State.HALTED, State.SAFE_MODE):
        TRANSITIONS[(_s, Event.FAULT)] = State.SAFE_MODE
    TRANSITIONS[(_s, Event.KILL)] = State.HALTED

TRANSIENT_FAULTS = ("data_stale", "broker_disconnected")
RECOVERY_CYCLES = 3
ERRORS_FOR_FAULT = 3


class IllegalTransition(Exception):
    def __init__(self, state: State, event: Event) -> None:
        super().__init__(f"{event.value} is not allowed in {state.value}")
        self.state, self.event = state, event


def next_state(state: State, event: Event, *, autonomy: int, has_positions: bool) -> State:
    """The whole policy in one pure function: same inputs → same state."""
    target = TRANSITIONS.get((state, event))
    if target is None:
        raise IllegalTransition(state, event)
    if target == RESUME:
        if autonomy <= 0:
            return State.STANDBY
        return State.MONITORING if has_positions else State.SCANNING
    return State(target)


AGENTS = ("analysis", "risk", "execution")
LEVEL = {"ok": "success", "warn": "warning", "blocked": "danger", "error": "danger", "idle": "info"}


@dataclass(slots=True)
class AgentStatus:
    id: str
    status: str = "idle"  # idle | working | ok | warn | blocked | error
    code: str = "waiting"
    params: dict[str, Any] = field(default_factory=dict)
    at: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "status": self.status, "code": self.code, "params": self.params, "at": self.at}


class Deck:
    def __init__(self, clock: Callable[[], float] = time.time, audit_size: int = 300) -> None:
        self.clock = clock
        self.state = State.BOOT
        self.since = clock()
        self.autonomy = 0  # 0 analysis only · 1 asks first · 2 trades itself
        self.has_positions = False
        self.agents = {a: AgentStatus(a) for a in AGENTS}
        self.audit: deque[dict[str, Any]] = deque(maxlen=audit_size)
        self.seq = 0
        self.fault: dict[str, Any] | None = None
        self._errors_in_row = 0
        self._healthy_in_row = 0

    # ── state machine ────────────────────────────────────────────
    def fire(self, event: Event, **params: Any) -> State:
        """Apply an event. Illegal events change nothing and are written to the audit log."""
        try:
            new = next_state(self.state, event, autonomy=self.autonomy, has_positions=self.has_positions)
        except IllegalTransition:
            self.log("illegal_transition", "warning", event=event.value, state=self.state.value)
            return self.state
        if new is not self.state:
            old, self.state, self.since = self.state, new, self.clock()
            self.log("transition", self._level(new), event=event.value, frm=old.value, to=new.value, **params)
        return self.state

    def try_fire(self, event: Event, **params: Any) -> bool:
        """Fire only if the event is legal now (used for best-effort lifecycle hints)."""
        if (self.state, event) not in TRANSITIONS:
            return False
        self.fire(event, **params)
        return True

    @staticmethod
    def _level(s: State) -> str:
        if s in (State.SAFE_MODE, State.HALTED):
            return "danger"
        if s in (State.AWAITING_APPROVAL, State.RISK_REVIEW):
            return "warning"
        if s in (State.EXECUTING, State.MONITORING):
            return "success"
        return "info"

    def set_autonomy(self, level: int) -> None:
        level = max(0, min(2, level))
        if level == self.autonomy:
            return
        self.log("autonomy", "info", frm=self.autonomy, to=level)
        self.autonomy = level
        if self.state in (State.RISK_REVIEW, State.EXECUTING, State.SAFE_MODE, State.HALTED, State.BOOT):
            return  # applied when the state machine resumes
        self.try_fire(Event.AUTONOMY_ON if level > 0 else Event.AUTONOMY_OFF)

    def can_open(self) -> bool:
        """New entries only outside safe mode and the kill switch."""
        return self.state not in (State.SAFE_MODE, State.HALTED)

    # ── health / safe mode ───────────────────────────────────────
    def cycle_failed(self, error: str) -> None:
        self._errors_in_row += 1
        self._healthy_in_row = 0
        if self._errors_in_row >= ERRORS_FOR_FAULT:
            self.enter_safe_mode("engine_errors", error=error[:120], count=self._errors_in_row)

    def cycle_ok(self, *, connected: bool, data_fresh: bool) -> None:
        self._errors_in_row = 0
        if not connected:
            self._healthy_in_row = 0
            self.enter_safe_mode("broker_disconnected")
            return
        if not data_fresh:
            self._healthy_in_row = 0
            self.enter_safe_mode("data_stale")
            return
        self._healthy_in_row += 1
        if (
            self.state is State.SAFE_MODE
            and self.fault is not None
            and self.fault["reason"] in TRANSIENT_FAULTS
            and self._healthy_in_row >= RECOVERY_CYCLES
        ):
            self.leave_safe_mode("auto")

    def enter_safe_mode(self, reason: str, **params: Any) -> bool:
        if self.state in (State.SAFE_MODE, State.HALTED):
            return False
        self.fault = {
            "reason": reason,
            "since": self.clock(),
            "auto_recover": reason in TRANSIENT_FAULTS,
            **params,
        }
        self.fire(Event.FAULT, reason=reason)
        self.log("safe_mode_on", "danger", reason=reason, **params)
        return True

    def leave_safe_mode(self, by: str) -> bool:
        if self.state is not State.SAFE_MODE:
            return False
        reason = self.fault["reason"] if self.fault else None
        self.fault = None
        self._healthy_in_row = 0
        self.fire(Event.RECOVERED, by=by)
        self.log("safe_mode_off", "success", by=by, reason=reason)
        return True

    # ── agents & audit ───────────────────────────────────────────
    def agent(self, agent_id: str, status: str, code: str, audit: bool = False, **params: Any) -> None:
        a = self.agents[agent_id]
        a.status, a.code, a.params, a.at = status, code, params, self.clock()
        if audit:
            self.log(f"{agent_id}.{code}", LEVEL.get(status, "info"), agent=agent_id, **params)

    def log(self, code: str, level: str, **params: Any) -> None:
        self.seq += 1
        self.audit.append(
            {"seq": self.seq, "ts": self.clock(), "code": code, "level": level, "params": params}
        )

    def to_dict(self, audit_limit: int = 40) -> dict[str, Any]:
        items = list(self.audit)[-audit_limit:]
        return {
            "state": self.state.value,
            "since": self.since,
            "autonomy": self.autonomy,
            "can_open": self.can_open(),
            "safe_mode": self.fault,
            "agents": [self.agents[a].to_dict() for a in AGENTS],
            "pending": self.agents["analysis"].params if self.state is State.AWAITING_APPROVAL else None,
            "audit": list(reversed(items)),
            "seq": self.seq,
        }
