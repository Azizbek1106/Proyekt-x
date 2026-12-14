from __future__ import annotations

import time
from decimal import Decimal as D

import pytest
from sqlalchemy import select

from app.brokers.paper import PaperBroker
from app.core.db import AuditLog, Database, JournalEntry, Trade
from app.core.events import EventBus
from app.domain.types import OrderRejected, Side
from app.execution.engine import TradingEngine
from app.market.simulator import MarketSimulator
from app.risk.officer import Proposal


@pytest.fixture
async def engine(settings):  # type: ignore[no-untyped-def]
    db = Database(settings.database_url)
    await db.create_all()
    sim = MarketSimulator(["EURUSD", "GBPUSD", "BTCUSDT"], seed=5, history_minutes=8 * 24 * 60)
    broker = PaperBroker(sim, D(1000), 100, max_slippage_ticks=0)
    eng = TradingEngine(settings, broker, EventBus(), db)
    await eng.broker.connect()
    eng.connected = True
    eng.started_mono = time.monotonic() - 100
    eng.status = "running"
    await eng.cycle()
    yield eng
    await db.dispose()


def manual(eng: TradingEngine, side: Side = Side.BUY) -> Proposal:
    t = eng.broker.sim.tick("EURUSD")  # type: ignore[attr-defined]
    px = t.price_for(side)
    return Proposal("EURUSD", side, px, px - side.sign * D("0.0020"), px + side.sign * D("0.0050"), "manual")


async def test_cycle_builds_analysis(engine: TradingEngine) -> None:
    assert engine.account is not None and engine.account.equity == D(1000)
    assert set(engine.analysis) == {"EURUSD", "GBPUSD", "BTCUSDT"}


async def test_manual_order_goes_through_risk_and_journal(engine: TradingEngine) -> None:
    decision, pos = await engine.manual_order(manual(engine), user_id=1)
    assert decision.approved and pos is not None
    async with engine.db.sessionmaker() as s:
        trades = (await s.execute(select(Trade))).scalars().all()
        kinds = {j.kind for j in (await s.execute(select(JournalEntry))).scalars().all()}
    assert len(trades) == 1 and trades[0].status == "open" and trades[0].origin == "manual"
    assert {"manual_decision", "order_opened"} <= kinds


async def test_rejected_order_never_reaches_broker(engine: TradingEngine) -> None:
    p = manual(engine)
    p.sl = p.entry + D("0.001")  # wrong side
    decision, pos = await engine.manual_order(p, 1)
    assert not decision.approved and pos is None
    assert not await engine.broker.get_open_positions()


async def test_kill_switch_closes_robot_positions_fast_and_latches(engine: TradingEngine) -> None:
    p = manual(engine)
    p.origin = "robot"
    p.strategy = "trend_pullback"
    decision = await engine.evaluate_proposal(p)
    assert decision.approved
    await engine._execute(p, decision, {})
    _, manual_pos = await engine.manual_order(_gbp(engine), 1)
    assert manual_pos is not None
    res = await engine.engage_kill("test", "unit test")
    assert res["seconds"] < 5 and len(res["closed"]) == 1
    left = await engine.broker.get_open_positions()
    assert [x.origin for x in left] == ["manual"]  # manual positions untouched
    assert engine.kill.engaged and engine.status_payload()["status"] == "killed"
    with pytest.raises(OrderRejected):
        await engine.set_mode("auto", 1)
    d2, pos2 = await engine.manual_order(manual(engine), 1)
    assert not d2.approved and pos2 is None
    await engine.rearm(1)
    assert not engine.kill.engaged
    assert engine.cfg.mode == "off"  # re-arming does NOT restart trading
    async with engine.db.sessionmaker() as s:
        actions = {a.action for a in (await s.execute(select(AuditLog))).scalars().all()}
    assert {"kill_switch", "kill_switch_rearm"} <= actions


def _gbp(engine: TradingEngine) -> Proposal:
    t = engine.broker.sim.tick("GBPUSD")  # type: ignore[attr-defined]
    return Proposal("GBPUSD", Side.SELL, t.bid, t.bid + D("0.0020"), t.bid - D("0.0050"), "manual")


async def test_kill_file_detected_by_cycle(engine: TradingEngine) -> None:
    engine.kill.path.write_text("{}")
    await engine.cycle()
    assert engine.guardian.killed and engine.cfg.mode == "off"


async def test_config_is_sanitized(engine: TradingEngine) -> None:
    cfg = await engine.update_config(
        {"risk_per_trade_pct": 50, "max_open_positions": 99, "symbols": ["NOPE"], "mode": "auto"}, 1
    )
    assert cfg.risk_per_trade_pct == 2.0
    assert cfg.max_open_positions == 10
    assert cfg.symbols == ["EURUSD", "GBPUSD", "BTCUSDT"]
    assert cfg.mode == "off"  # mode cannot be changed through config


async def test_sl_close_is_journaled_and_counted(engine: TradingEngine) -> None:
    _, pos = await engine.manual_order(manual(engine), 1)
    assert pos is not None
    broker: PaperBroker = engine.broker  # type: ignore[assignment]
    broker.sim.states["EURUSD"].price = float(pos.sl) - 0.00002  # tiny gap through the stop
    broker.process_protection()
    await engine.cycle()
    async with engine.db.sessionmaker() as s:
        t = (await s.execute(select(Trade))).scalars().one()
    assert t.status == "closed" and t.close_reason == "sl" and t.profit < 0
    assert t.r_multiple is not None and D("-1.3") < t.r_multiple < D("-0.8")


async def test_off_mode_is_silent(engine: TradingEngine) -> None:
    """In "off" mode the engine keeps analysing but never journals signals, notifies or trades."""
    assert engine.cfg.mode == "off"
    engine.cfg.min_confidence = 0  # every signal counts as "strong"
    for _ in range(3):
        engine._last_eval.clear()
        await engine.cycle()
    async with engine.db.sessionmaker() as s:
        kinds = [j.kind for j in (await s.execute(select(JournalEntry))).scalars().all()]
        trades = (await s.execute(select(Trade))).scalars().all()
    assert "signal" not in kinds and not trades
    assert engine.analysis  # analysis is still produced for the UI


async def test_restart_marks_vanished_positions_orphaned(engine: TradingEngine, settings) -> None:  # type: ignore[no-untyped-def]
    """A trade the journal has as open but the broker lost (e.g. paper reset) must not stay 'open' forever."""
    _, pos = await engine.manual_order(manual(engine), 1)
    assert pos is not None
    sim = MarketSimulator(["EURUSD", "GBPUSD", "BTCUSDT"], seed=6, history_minutes=2 * 24 * 60)
    fresh = TradingEngine(settings, PaperBroker(sim, D(1000), 100), EventBus(), engine.db)  # "after restart"
    await fresh.broker.connect()
    await fresh._reconcile()
    async with engine.db.sessionmaker() as s:
        t = (await s.execute(select(Trade))).scalars().one()
    assert t.status == "orphaned" and t.close_reason == "restart"
    [n] = [n for n in fresh.notifications if n["code"] == "orphaned_positions"]
    assert n["level"] == "critical" and n["params"] == {"count": 1, "symbols": "EURUSD"}
    await fresh._reconcile()  # idempotent: nothing new to report
    assert sum(n["code"] == "orphaned_positions" for n in fresh.notifications) == 1


async def test_paper_account_survives_engine_restart(settings) -> None:  # type: ignore[no-untyped-def]
    """Phone app closed and reopened: same balance, the open trade continues (not orphaned)."""
    db = Database(settings.database_url)
    await db.create_all()

    def new_engine() -> TradingEngine:
        sim = MarketSimulator(["EURUSD", "GBPUSD", "BTCUSDT"], seed=5, history_minutes=2 * 24 * 60)
        return TradingEngine(settings, PaperBroker(sim, D(1000), 100, max_slippage_ticks=0), EventBus(), db)

    first = new_engine()
    await first.start()
    _, pos = await first.manual_order(manual(first), 1)
    assert pos is not None
    first.broker.sim.states["EURUSD"].price = float(pos.entry_price) + 0.0004  # type: ignore[attr-defined]
    balance = first.broker.balance  # type: ignore[attr-defined]
    await first.stop()

    second = new_engine()
    await second.start()
    try:
        assert second.broker.balance == balance  # type: ignore[attr-defined]
        assert [p.id for p in second.positions] == [pos.id]
        assert second.broker.sim.states["EURUSD"].price == float(pos.entry_price) + 0.0004  # type: ignore[attr-defined]
        async with db.sessionmaker() as s:
            t = (await s.execute(select(Trade))).scalars().one()
        assert t.status == "open"
        assert not [n for n in second.notifications if n["code"] == "orphaned_positions"]
    finally:
        await second.stop()
        await db.dispose()


async def test_safe_mode_blocks_new_orders_until_resumed(engine: TradingEngine) -> None:
    from app.execution.deck import State

    assert engine.deck.state in (State.STANDBY, State.SCANNING, State.MONITORING)
    engine.deck.enter_safe_mode("engine_errors", error="test")
    d, pos = await engine.manual_order(manual(engine), 1)
    assert not d.approved and pos is None and d.checks[0].code == "safe_mode"
    assert not await engine.broker.get_open_positions()
    assert await engine.resume_safe_mode(1)
    d2, pos2 = await engine.manual_order(manual(engine), 1)
    assert d2.approved and pos2 is not None
    codes = [e["code"] for e in engine.deck.audit]
    assert {"safe_mode_on", "safe_mode_off", "risk.approved", "execution.filled"} <= set(codes)


async def test_asks_first_mode_waits_for_approval(engine: TradingEngine) -> None:
    from app.analysis.analyzer import analyze
    from app.execution.deck import State

    await engine.set_mode("signals", 1)
    ctx = engine.contexts["EURUSD"]
    sig = next(iter(analyze(ctx).signals), None)
    if sig is None:  # synthetic data without a setup: build one from the context
        from datetime import UTC, datetime

        from app.domain.types import Signal

        px = float(ctx.close)
        sig = Signal("EURUSD", "15m", Side.BUY, px, px - 0.002, px + 0.005, 80, "test", datetime.now(UTC))
    engine._setups["EURUSD"] = sig
    engine._sync_setups()
    assert engine.deck.state is State.AWAITING_APPROVAL
    assert engine.deck.to_dict()["pending"]["symbol"] == "EURUSD"
    engine._setups.clear()
    engine._sync_setups()
    assert engine.deck.state in (State.SCANNING, State.MONITORING)


async def test_kill_switch_halts_the_deck(engine: TradingEngine) -> None:
    from app.execution.deck import State

    await engine.engage_kill("test", "unit")
    assert engine.deck.state is State.HALTED and not engine.deck.can_open()
    await engine.rearm(1)
    assert engine.deck.state is State.STANDBY
