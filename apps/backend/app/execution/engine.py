"""TradingEngine — orchestrates market data → analysis → RiskOfficer → broker → journal → UI.

Design rules:
- The loop never crashes: every cycle is wrapped; errors are counted, logged and surfaced.
- Robot only touches its own positions (origin == "robot"); manual positions are left alone.
- Nothing reaches the broker without RiskOfficer approval.
- Kill switch is file-backed and latching; it needs explicit human re-arming.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.analysis.analyzer import AnalysisResult, analyze
from app.analysis.context import MarketContext, build_context
from app.analysis.explain import render_all
from app.analysis.strategies import REGISTRY
from app.brokers.base import BrokerAdapter
from app.brokers.paper import PaperBroker
from app.core.config import HARD_MAX_RISK_PER_TRADE_PCT, Settings
from app.core.db import Database
from app.core.events import EventBus
from app.core.logging import get_logger
from app.domain.types import (
    AccountInfo,
    ClosedDeal,
    D,
    OrderRejected,
    OrderRequest,
    Position,
    Side,
    Signal,
    tf_seconds,
)
from app.execution.deck import Deck, Event, State
from app.execution.journal import Journal
from app.execution.killswitch import KillSwitch
from app.execution.trailing import ManageConfig, ModifySL, PartialClose, manage
from app.market.live import MarketDataUnavailable
from app.risk.guardian import EquityGuardian, GuardLimits, GuardState
from app.risk.officer import Check, Decision, Proposal, RiskLimits, RiskOfficer
from app.risk.portfolio import correlation_matrix
from app.risk.sizing import RateUnavailable, money_at_risk, quote_to_account_rate
from app.services.kv import kv_get, kv_set

log = get_logger(__name__)
PAPER_KEY = "paper_account"
ZERO = Decimal(0)
MODES = ("off", "signals", "auto")
AUTONOMY = {"off": 0, "signals": 1, "auto": 2}  # the deck's autonomy level for each mode
MARKET_STALE_SEC = 30.0  # no fresh quotes for this long → safe mode


@dataclass
class BotConfig:
    """User-tunable settings (persisted). Hard caps are enforced in `sanitize`."""

    mode: str = "off"
    symbols: list[str] = field(default_factory=list)
    strategies: dict[str, bool] = field(default_factory=dict)
    min_confidence: int = 60
    risk_per_trade_pct: float = 1.0
    max_open_positions: int = 3
    min_rr: float = 1.5
    max_portfolio_risk_pct: float = 3.0
    close_on_kill: bool = True
    breakeven: bool = True
    partial: bool = True
    trailing: bool = True
    max_hold_bars: int = 96
    exit_on_opposite_signal: bool = True
    use_council: bool = True  # trade only when the AI agent council agrees with the strategy's direction

    @classmethod
    def default(cls, s: Settings) -> BotConfig:
        return cls(
            symbols=list(s.symbols),
            strategies={name: not st.experimental for name, st in REGISTRY.items()},
            min_confidence=s.MIN_CONFIDENCE,
            risk_per_trade_pct=float(s.RISK_PER_TRADE_PCT),
            max_open_positions=s.MAX_OPEN_POSITIONS,
            min_rr=float(s.MIN_RR_RATIO),
            max_portfolio_risk_pct=float(s.MAX_PORTFOLIO_RISK_PCT),
        )

    def sanitize(self, allowed_symbols: list[str]) -> BotConfig:
        self.mode = self.mode if self.mode in MODES else "off"
        self.symbols = [x for x in self.symbols if x in allowed_symbols] or list(allowed_symbols)
        self.strategies = {k: bool(self.strategies.get(k, not REGISTRY[k].experimental)) for k in REGISTRY}
        self.min_confidence = int(min(max(self.min_confidence, 40), 100))
        self.risk_per_trade_pct = float(
            min(max(self.risk_per_trade_pct, 0.1), float(HARD_MAX_RISK_PER_TRADE_PCT))
        )
        self.max_open_positions = int(min(max(self.max_open_positions, 1), 10))
        self.min_rr = float(min(max(self.min_rr, 1.0), 5.0))
        self.max_portfolio_risk_pct = float(min(max(self.max_portfolio_risk_pct, 0.5), 6.0))
        self.max_hold_bars = int(min(max(self.max_hold_bars, 4), 1000))
        return self


class TradingEngine:
    def __init__(self, settings: Settings, broker: BrokerAdapter, bus: EventBus, db: Database) -> None:
        self.s = settings
        self.broker = broker
        self.bus = bus
        self.db = db
        self.kill = KillSwitch(settings.DATA_DIR)
        self.guardian = EquityGuardian(
            GuardLimits(
                settings.MAX_DAILY_LOSS_PCT,
                settings.MAX_WEEKLY_LOSS_PCT,
                settings.LOSS_STREAK_HALVE,
                settings.LOSS_STREAK_PAUSE,
                settings.LOSS_STREAK_PAUSE_MIN,
                settings.MAX_TRADES_PER_DAY,
            )
        )
        self.cfg = BotConfig.default(settings).sanitize([x.symbol for x in broker.symbols()])
        self.officer = RiskOfficer(RiskLimits.from_settings(settings), self.guardian)
        self.journal = Journal(db.sessionmaker, broker.name, "demo" if broker.is_demo else "real")
        self.analysis: dict[str, dict[str, Any]] = {}
        self.contexts: dict[str, MarketContext] = {}
        self._last_eval: dict[str, int] = {}
        self._htf_closes: dict[str, list[float]] = {}
        self._htf_stamp: dict[str, int] = {}
        self.correlations: dict[str, dict[str, float]] = {}
        self.flags: dict[str, dict[str, bool]] = {}
        self._partial_profit: dict[str, Decimal] = {}
        self._meta: dict[str, dict[str, Any]] = {}
        self.account: AccountInfo | None = None
        self.positions: list[Position] = []
        self.status = "stopped"
        self.error: str | None = None
        self.errors = 0
        self.started_mono: float | None = None
        self.last_cycle: float | None = None
        self.connected = False
        self.latency_ms: float | None = None
        self.tickers: dict[str, dict[str, Any]] = {}
        self.notifications: deque[dict[str, Any]] = deque(maxlen=100)
        self._tasks: list[asyncio.Task[None]] = []
        self._lock = asyncio.Lock()
        self._last_persist = 0.0
        self._last_forecast_check = 0.0
        self.deck = Deck()
        self._setups: dict[str, Signal] = {}  # strong, council-agreed setups per symbol (latest analysis)
        self._last_tick_ok = time.monotonic()

    # ── lifecycle ────────────────────────────────────────────────
    async def start(self) -> None:
        await self.broker.connect()
        if self.s.DEMO_MODE and not self.broker.is_demo:
            await self.broker.disconnect()
            raise RuntimeError("DEMO_MODE=true but the broker account is REAL — refusing to start")
        self.connected = True
        if isinstance(self.broker, PaperBroker):
            paper = await kv_get(self.db.sessionmaker, self._paper_key())
            if paper:
                try:
                    self.broker.restore(paper)
                except Exception as e:  # a bad snapshot must not keep the robot from starting
                    log.warning("paper account not restored", extra={"err": str(e)})
        saved = await kv_get(self.db.sessionmaker, "bot_config")
        if saved:
            known = {k: v for k, v in saved.items() if k in BotConfig.__dataclass_fields__}
            self.cfg = BotConfig(**{**asdict(BotConfig.default(self.s)), **known})
        self.cfg.sanitize([x.symbol for x in self.broker.symbols()])
        self._apply_cfg()
        g = await kv_get(self.db.sessionmaker, "guardian")
        if g:
            with contextlib.suppress(Exception):
                self.guardian.restore(g)
        if self.kill.engaged:
            self.guardian.kill()
            self.cfg.mode = "off"
        acct = await self.broker.account_info()
        if acct.equity <= 0:
            self.status, self.error = "error", "non_positive_equity"
        self.account = acct
        await self._reconcile()
        self.started_mono = time.monotonic()
        self.status = "running" if self.status != "error" else self.status
        self.deck.autonomy = AUTONOMY.get(self.cfg.mode, 0)
        self.deck.has_positions = bool(self.positions)
        self.deck.fire(Event.STARTED)
        if self.guardian.killed:
            self.deck.fire(Event.KILL, by="file")
        if self.status == "error":
            self.deck.enter_safe_mode(self.error or "start_error")
        if isinstance(self.broker, PaperBroker):
            self._tasks.append(asyncio.create_task(self._paper_market_loop(self.broker)))
        else:
            self._tasks.append(asyncio.create_task(self._poll_market_loop()))
        self._tasks.append(asyncio.create_task(self._engine_loop()))
        await self.journal.audit(
            "engine_start", details={"broker": self.broker.name, "demo": self.broker.is_demo}
        )

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        self._tasks.clear()
        with contextlib.suppress(Exception):
            await self._persist()
        with contextlib.suppress(Exception):
            await self.broker.disconnect()
        self.status = "stopped"

    async def _persist(self) -> None:
        """State that must survive a restart (the journal itself is written as things happen)."""
        await kv_set(self.db.sessionmaker, "guardian", self.guardian.snapshot())
        if isinstance(self.broker, PaperBroker):
            await kv_set(self.db.sessionmaker, self._paper_key(), self.broker.snapshot())

    def _paper_key(self) -> str:
        """One virtual account per price source: simulator money never mixes with real-price demo."""
        src = self.broker.market.source if isinstance(self.broker, PaperBroker) else ""
        return PAPER_KEY if src in ("", "sim") else f"{PAPER_KEY}:{src}"

    def market_info(self) -> dict[str, Any]:
        market = getattr(self.broker, "market", None)  # paper and Binance keep a live price feed
        if market is not None:
            return dict(market.info())
        return {
            "source": self.broker.name,
            "simulated": False,
            "connected": self.connected,
            "fresh": self._data_fresh(),
            "error": None,
        }

    def _apply_cfg(self) -> None:
        self.officer.limits = RiskLimits.from_settings(
            self.s,
            {
                "risk_per_trade_pct": self.cfg.risk_per_trade_pct,
                "max_open_positions": self.cfg.max_open_positions,
                "min_rr": self.cfg.min_rr,
                "max_portfolio_risk_pct": self.cfg.max_portfolio_risk_pct,
            },
        )
        self.officer.limits.leverage = getattr(self.broker, "leverage", self.s.PAPER_LEVERAGE)

    async def update_config(self, patch: dict[str, Any], user_id: int | None) -> BotConfig:
        data = {**asdict(self.cfg), **{k: v for k, v in patch.items() if k in BotConfig.__dataclass_fields__}}
        data["mode"] = self.cfg.mode  # mode changes go through set_mode()
        self.cfg = BotConfig(**data).sanitize([x.symbol for x in self.broker.symbols()])
        self._apply_cfg()
        await kv_set(self.db.sessionmaker, "bot_config", asdict(self.cfg))
        await self.journal.audit("bot_settings", user_id, {"patch": patch})
        await self._publish_status()
        return self.cfg

    async def set_mode(self, mode: str, user_id: int | None) -> None:
        if mode not in MODES:
            raise ValueError("invalid mode")
        if mode != "off" and self.guardian.killed:
            raise OrderRejected("kill_switch_engaged")
        self.cfg.mode = mode
        self.deck.set_autonomy(AUTONOMY[mode])
        await kv_set(self.db.sessionmaker, "bot_config", asdict(self.cfg))
        await self.journal.audit("bot_mode", user_id, {"mode": mode})
        await self.notify("info", "mode_changed", {"mode": mode})
        await self._publish_status()

    # ── kill switch ──────────────────────────────────────────────
    async def engage_kill(
        self, by: str, reason: str = "manual", close_positions: bool | None = None, user_id: int | None = None
    ) -> dict[str, Any]:
        t0 = time.monotonic()
        self.kill.engage(by, reason)  # file first: works even if everything else fails
        self.guardian.kill()
        self.cfg.mode = "off"
        with contextlib.suppress(Exception):
            self.deck.fire(Event.KILL, by=by, reason=reason)
            self.deck.set_autonomy(0)
        closed: list[str] = []
        failed: list[str] = []
        if close_positions if close_positions is not None else self.cfg.close_on_kill:
            robot = [p for p in await self.broker.get_open_positions() if p.origin == "robot"]

            async def _close(p: Position) -> None:
                try:
                    deal = await asyncio.wait_for(self.broker.close_position(p.id, reason="kill_switch"), 4.0)
                    await self._on_closed(deal)
                    closed.append(p.id)
                except Exception:
                    failed.append(p.id)

            await asyncio.gather(*(_close(p) for p in robot))
        elapsed = round(time.monotonic() - t0, 3)
        with contextlib.suppress(Exception):
            await kv_set(self.db.sessionmaker, "bot_config", asdict(self.cfg))
            await self.journal.audit(
                "kill_switch",
                user_id,
                {"by": by, "reason": reason, "closed": closed, "failed": failed, "seconds": elapsed},
            )
        await self.notify("critical", "kill_switch_engaged", {"closed": len(closed), "failed": len(failed)})
        await self._publish_status()
        return {"closed": closed, "failed": failed, "seconds": elapsed}

    async def rearm(self, user_id: int | None) -> None:
        self.kill.release()
        self.guardian.rearm()
        self.deck.fire(Event.REARM)
        await self.journal.audit("kill_switch_rearm", user_id)
        await self.notify("info", "kill_switch_released", {})
        await self._publish_status()

    # ── loops ────────────────────────────────────────────────────
    async def _paper_market_loop(self, broker: PaperBroker) -> None:
        last = time.monotonic()
        last_pub = 0.0
        while True:
            await asyncio.sleep(0.25)
            now = time.monotonic()
            broker.sim.step(now - last)
            last = now
            broker.process_protection()
            if now - last_pub >= 0.5:
                last_pub = now
                await self._publish_tickers()

    async def _poll_market_loop(self) -> None:
        last_ping = 0.0
        while True:
            try:
                if time.monotonic() - last_ping > 10:
                    self.latency_ms = await self.broker.ping()
                    self.connected = self.latency_ms is not None
                    last_ping = time.monotonic()
                protect = getattr(self.broker, "process_protection", None)
                if protect and not self.broker.native_protection:
                    await protect()
                await self._publish_tickers()
            except Exception as e:
                self.connected = False
                log.warning("market poll failed", extra={"err": str(e)})
            await asyncio.sleep(2.0)

    async def _engine_loop(self) -> None:
        while True:
            before = self.deck.state
            try:
                async with self._lock:
                    await self.cycle()
                self.error = None
                self.deck.cycle_ok(connected=self.connected, data_fresh=self._data_fresh())
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.errors += 1
                self.error = str(e)[:300]
                log.exception("engine cycle failed")
                if self.connected:
                    self.deck.cycle_failed(self.error)
                else:
                    self.deck.enter_safe_mode("broker_disconnected")
            await self._on_deck_change(before)
            await asyncio.sleep(self.s.ENGINE_INTERVAL_SEC)

    async def cycle(self) -> None:
        now = self.broker.now()
        if self.deck.state is State.BOOT:  # engine driven without start() (tests, device warm-up)
            self.deck.autonomy = AUTONOMY.get(self.cfg.mode, 0)
            self.deck.fire(Event.STARTED)
        self.deck.try_fire(Event.ABORT)  # nothing is in flight between cycles (both hold the lock)
        if self.kill.engaged and not self.guardian.killed:
            await self.engage_kill("file", "kill file present")
        for deal in await self.broker.drain_closed():
            await self._on_closed(deal)
        acct = await self.broker.account_info()
        self.account = acct
        for ev in self.guardian.update_equity(now, acct.equity):
            await self.notify("warning" if ev not in ("daily_reset", "cooldown_over") else "info", ev, {})
        self.positions = await self.broker.get_open_positions()
        await self._manage_positions(now)
        self.deck.has_positions = bool(self.positions)
        self.deck.try_fire(Event.SYNC)
        if self.positions:
            self.deck.agent("execution", "ok", "managing", n=len(self.positions))
        elif self.deck.agents["execution"].code == "managing":
            self.deck.agent("execution", "idle", "waiting")
        await self._evaluate_symbols(now)
        self._sync_setups()
        self.last_cycle = time.time()
        if time.monotonic() - self._last_persist > 10:
            self._last_persist = time.monotonic()
            await self._persist()
        if time.monotonic() - self._last_forecast_check > 15:
            self._last_forecast_check = time.monotonic()
            from app.services.forecasts import resolve_due

            await resolve_due(self)
        await self.bus.publish("account", self.account_payload())
        await self.bus.publish("positions", [p.to_dict() for p in self.positions])
        await self._publish_status()
        await self.bus.publish("heartbeat", {"ts": self.last_cycle})

    # ── analysis & entries ───────────────────────────────────────
    def enabled_strategies(self) -> list[Any]:
        return [REGISTRY[k] for k, on in self.cfg.strategies.items() if on and k in REGISTRY]

    @property
    def warming_up(self) -> bool:
        return self.started_mono is None or time.monotonic() - self.started_mono < self.s.WARMUP_SECONDS

    async def _analyze(
        self, symbol: str, timeframe: str | None = None, htf: str | None = None
    ) -> tuple[MarketContext | None, AnalysisResult | None]:
        tf = timeframe or self.s.TRADING_TIMEFRAME
        htf = htf or self.s.HIGHER_TIMEFRAME
        ltf_c = await self.broker.get_candles(symbol, tf, 400)
        htf_c = await self.broker.get_candles(symbol, htf, 300)
        try:
            tick = await self.broker.get_ticker(symbol)
        except MarketDataUnavailable:  # live feed still connecting: nothing to analyse yet
            return None, None
        ctx = await asyncio.to_thread(build_context, symbol, tf, ltf_c, htf_c, float(tick.spread))
        if ctx is None:
            return None, None
        res = await asyncio.to_thread(analyze, ctx, self.enabled_strategies())
        return ctx, res

    async def analyze_symbol(
        self, symbol: str, timeframe: str | None = None, htf: str | None = None
    ) -> dict[str, Any] | None:
        _, res = await self._analyze(symbol, timeframe, htf)
        return res.payload if res else None

    async def _evaluate_symbols(self, now: datetime) -> None:
        tf = self.s.TRADING_TIMEFRAME
        for sym in self.cfg.symbols:
            candles = await self.broker.get_candles(sym, tf, 2)
            if not candles:
                continue
            stamp = int(candles[-1].time.timestamp())
            if self._last_eval.get(sym) == stamp:
                continue
            ctx, res = await self._analyze(sym)
            self._last_eval[sym] = stamp
            if ctx is None or res is None:
                continue
            payload = res.payload
            self.contexts[sym], self.analysis[sym] = ctx, payload
            self._update_correlation_input(sym, ctx)
            await self.bus.publish(
                "analysis",
                {
                    "symbol": sym,
                    "regime": payload["regime"],
                    "signals": payload["signals"][:1],
                    "time": payload["time"],
                },
            )
            strong = [
                s
                for s in res.signals
                if s.confidence >= self.cfg.min_confidence
                and (not self.cfg.use_council or res.council is None or res.council.agrees(s.side.value))
            ]
            if strong:
                self._setups[sym] = strong[0]
            else:
                self._setups.pop(sym, None)
            if self.cfg.mode == "off":  # "off" means the robot stays silent: analysis only, no alerts/actions
                continue
            for sig in strong[:1]:
                council = res.council.to_dict() if res.council else None
                await self.journal.log(
                    "signal",
                    {**sig.to_dict(), "explanation": render_all(sig.reasons), "council": council},
                    sym,
                )
                await self.notify(
                    "signal",
                    "new_signal",
                    {
                        "symbol": sym,
                        "side": sig.side.value,
                        "confidence": sig.confidence,
                        "strategy": sig.strategy,
                    },
                )
            if self.cfg.mode == "auto" and self.cfg.exit_on_opposite_signal and strong:
                for p in [p for p in self.positions if p.symbol == sym and p.origin == "robot"]:
                    if strong[0].side is not p.side:
                        await self._close_robot(p, "signal")
            if self.cfg.mode == "auto" and strong and not self.warming_up and self.status == "running":
                await self._try_open(strong[0])

    def _update_correlation_input(self, sym: str, ctx: MarketContext) -> None:
        stamp = int(ctx.htf.index[-1].timestamp()) if len(ctx.htf) else 0
        if self._htf_stamp.get(sym) == stamp:
            return
        self._htf_stamp[sym] = stamp
        self._htf_closes[sym] = ctx.htf["close"].tolist()[-200:]
        self.correlations = correlation_matrix(self._htf_closes)

    async def _mids(self) -> dict[str, Decimal]:
        if isinstance(self.broker, PaperBroker):
            return self.broker.mids()
        out: dict[str, Decimal] = {}
        for spec in self.broker.symbols():
            with contextlib.suppress(Exception):
                out[spec.symbol] = (await self.broker.get_ticker(spec.symbol)).mid
        return out

    async def evaluate_proposal(self, p: Proposal) -> Decision:
        if not self.deck.can_open():  # safe mode / kill switch: no new risk, whatever the setup
            reason = self.deck.fault["reason"] if self.deck.fault else self.deck.state.value
            return Decision(False, [Check("safe_mode", False, {"reason": reason})])
        spec = self.broker.spec(p.symbol)
        tick = await self.broker.get_ticker(p.symbol)
        acct = self.account or await self.broker.account_info()
        positions = await self.broker.get_open_positions()
        return self.officer.evaluate(
            p,
            now=self.broker.now(),
            account=acct,
            positions=positions,
            spec=spec,
            tick=tick,
            mids=await self._mids(),
            specs={x.symbol: x for x in self.broker.symbols()},
            correlations=self.correlations,
        )

    async def _try_open(self, sig: Signal) -> Position | None:
        if sig.side is Side.SELL and not self.broker.supports_short:
            return None
        if not self.deck.can_open():
            return None
        self.deck.try_fire(Event.SETUP_FOUND, symbol=sig.symbol, side=sig.side.value)
        self.deck.try_fire(Event.REVIEW, symbol=sig.symbol)
        spec = self.broker.spec(sig.symbol)
        tick = await self.broker.get_ticker(sig.symbol)
        p = Proposal(
            sig.symbol,
            sig.side,
            tick.price_for(sig.side),
            spec.round_price(D(sig.sl)),
            spec.round_price(D(sig.tp)),
            "robot",
            sig.strategy,
            sig.confidence,
        )
        decision = await self.evaluate_proposal(p)
        await self.journal.log(
            "risk_decision", {"signal": sig.to_dict(), "decision": decision.to_dict()}, sig.symbol
        )
        self._deck_risk(p, decision)
        if not decision.approved:
            rej = decision.rejection
            await self.bus.publish(
                "veto",
                {"symbol": sig.symbol, "strategy": sig.strategy, "rejection": rej.to_dict() if rej else None},
            )
            return None
        reason = {"signal": sig.to_dict(), "explanation": render_all(sig.reasons), "risk": decision.to_dict()}
        return await self._execute(p, decision, reason)

    async def _execute(self, p: Proposal, decision: Decision, reason: dict[str, Any]) -> Position | None:
        assert decision.approved and p.sl is not None, "unapproved order must never reach the broker"
        req = OrderRequest(
            p.symbol,
            p.side,
            decision.volume,
            p.sl,
            p.tp,
            f"{'r' if p.origin == 'robot' else 'm'}-{uuid.uuid4().hex[:20]}",
            p.strategy,
            p.origin,
            p.confidence,
            decision.risk_amount,
            reason,
        )
        try:
            pos = await self.broker.place_order(req)
        except OrderRejected as e:
            self.deck.try_fire(Event.ORDER_FAILED, symbol=p.symbol)
            self.deck.agent(
                "execution", "error", "broker_rejected", audit=True, symbol=p.symbol, reason=e.code
            )
            await self.journal.log("order_rejected", {"code": e.code, "params": e.params}, p.symbol)
            await self.notify("error", "order_rejected", {"symbol": p.symbol, "code": e.code})
            return None
        self.guardian.record_open()
        self.deck.has_positions = True
        self._setups.pop(p.symbol, None)  # acted on: don't offer the same setup again
        self.deck.try_fire(Event.FILLED, symbol=p.symbol)
        self.deck.agent(
            "execution",
            "ok",
            "filled",
            audit=True,
            symbol=p.symbol,
            side=p.side.value,
            volume=str(pos.volume),
        )
        self.flags[pos.id] = {"be": False, "partial": False}
        await self.journal.record_open(pos, p.confidence, reason)
        await self.journal.log(
            "order_opened", {"position": pos.to_dict(), "volume": str(decision.volume)}, p.symbol
        )
        await self.notify(
            "trade",
            "order_opened",
            {
                "symbol": p.symbol,
                "side": p.side.value,
                "volume": str(pos.volume),
                "price": str(pos.entry_price),
            },
        )
        self.positions = await self.broker.get_open_positions()
        return pos

    async def manual_order(self, p: Proposal, user_id: int | None) -> tuple[Decision, Position | None]:
        async with self._lock:
            self.deck.try_fire(Event.REVIEW, symbol=p.symbol, origin="manual")
            decision = await self.evaluate_proposal(p)
            self._deck_risk(p, decision)
            await self.journal.log(
                "manual_decision",
                {
                    "proposal": {"symbol": p.symbol, "side": p.side.value, "sl": str(p.sl), "tp": str(p.tp)},
                    "decision": decision.to_dict(),
                },
                p.symbol,
            )
            if not decision.approved:
                return decision, None
            pos = await self._execute(
                p, decision, {"manual": True, "user_id": user_id, "risk": decision.to_dict()}
            )
            await self.journal.audit(
                "manual_order",
                user_id,
                {"symbol": p.symbol, "side": p.side.value, "volume": str(decision.volume)},
            )
            return decision, pos

    # ── position management ──────────────────────────────────────
    async def _manage_positions(self, now: datetime) -> None:
        mcfg = ManageConfig(
            self.s.BREAKEVEN_AT_R,
            self.s.PARTIAL_CLOSE_AT_R,
            self.s.PARTIAL_CLOSE_FRACTION,
            self.s.TRAILING_ATR_MULT,
            self.cfg.breakeven,
            self.cfg.partial,
            self.cfg.trailing,
        )
        tf_sec = tf_seconds(self.s.TRADING_TIMEFRAME)
        for pos in list(self.positions):
            if pos.origin != "robot":
                continue
            ctx = self.contexts.get(pos.symbol)
            if ctx is None:
                continue
            f = self.flags.setdefault(pos.id, {"be": pos.breakeven_done, "partial": pos.partial_done})
            pos.breakeven_done, pos.partial_done = f["be"], f["partial"]
            spec = self.broker.spec(pos.symbol)
            tick = await self.broker.get_ticker(pos.symbol)
            price = tick.price_for(pos.side, opening=False)
            atr = D(ctx.atr)
            try:
                for act in manage(pos, price, atr, spec, mcfg):
                    if isinstance(act, PartialClose):
                        deal = await self.broker.close_position(pos.id, act.volume, "partial")
                        f["partial"] = True
                        await self._on_closed(deal)
                    elif isinstance(act, ModifySL):
                        upd = await self.broker.modify_order(pos.id, act.new_sl, None)
                        if act.reason == "breakeven":
                            f["be"] = True
                        await self.journal.update_stops(pos.id, upd.sl, upd.tp)
                        await self.journal.log(
                            "stop_moved",
                            {"position": pos.id, "sl": str(act.new_sl), "reason": act.reason},
                            pos.symbol,
                        )
            except OrderRejected as e:
                await self.journal.log("manage_rejected", {"position": pos.id, "code": e.code}, pos.symbol)
            held_bars = (now - pos.open_time).total_seconds() / tf_sec
            r = pos.r_distance()
            progress = (price - pos.entry_price) * pos.side.sign / r if r > 0 else ZERO
            if (
                held_bars >= self.cfg.max_hold_bars
                and progress < Decimal("0.5")
                and pos.id in {x.id for x in await self.broker.get_open_positions()}
            ):
                await self._close_robot(pos, "time")

    async def _close_robot(self, pos: Position, reason: str) -> None:
        try:
            deal = await self.broker.close_position(pos.id, reason=reason)
        except OrderRejected:
            return
        await self._on_closed(deal)

    async def close_position(self, position_id: str, user_id: int | None) -> ClosedDeal:
        async with self._lock:
            deal = await self.broker.close_position(position_id, reason="manual")
            await self._on_closed(deal)
            await self.journal.audit("close_position", user_id, {"position": position_id})
            return deal

    async def _on_closed(self, deal: ClosedDeal) -> None:
        await self.journal.record_close(deal)
        if deal.partial:
            self._partial_profit[deal.position_id] = (
                self._partial_profit.get(deal.position_id, ZERO) + deal.profit
            )
            await self.notify(
                "trade",
                "partial_closed",
                {"symbol": deal.symbol, "profit": str(deal.profit.quantize(D("0.01")))},
            )
            return
        total = deal.profit + self._partial_profit.pop(deal.position_id, ZERO)
        self.flags.pop(deal.position_id, None)
        if deal.origin == "robot":
            for ev in self.guardian.record_result(self.broker.now(), total):
                await self.notify("warning", ev, {})
        await self.journal.log(
            "position_closed",
            {
                "position": deal.position_id,
                "reason": deal.reason,
                "profit": str(total),
                "exit": str(deal.exit_price),
            },
            deal.symbol,
        )
        await self.notify(
            "trade",
            "position_closed",
            {"symbol": deal.symbol, "reason": deal.reason, "profit": str(total.quantize(D("0.01")))},
        )
        await self.bus.publish("trade", {"position_id": deal.position_id})

    async def _reconcile(self) -> None:
        """On start: adopt open positions from the broker so nothing is orphaned.

        Trades the journal still has as open but the broker no longer reports (paper account reset,
        spot positions tracked in memory, closed elsewhere while we were down) are marked `orphaned`
        and raised as a critical notification: the robot is NOT protecting them any more.
        """
        self.positions = await self.broker.get_open_positions()
        for p in self.positions:
            self.flags.setdefault(p.id, {"be": p.breakeven_done, "partial": p.partial_done})
        orphans = await self.journal.mark_orphans({p.id for p in self.positions})
        await self.journal.log(
            "reconcile", {"open_positions": [p.to_dict() for p in self.positions], "orphaned": orphans}
        )
        if orphans:
            await self.notify(
                "critical",
                "orphaned_positions",
                {"count": len(orphans), "symbols": ", ".join(sorted({o["symbol"] for o in orphans}))},
            )

    # ── outputs ──────────────────────────────────────────────────
    async def notify(self, level: str, code: str, params: dict[str, Any]) -> None:
        n = {"id": uuid.uuid4().hex[:10], "level": level, "code": code, "params": params, "ts": time.time()}
        self.notifications.appendleft(n)
        await self.bus.publish("notification", n)

    def open_risk(self) -> Decimal:
        total = ZERO
        mids = self.broker.mids() if isinstance(self.broker, PaperBroker) else {}
        for p in self.positions:
            spec = self.broker.spec(p.symbol)
            try:
                rate = quote_to_account_rate(spec, mids or {p.symbol: p.current_price or p.entry_price})
            except RateUnavailable:
                continue
            total += money_at_risk(p.entry_price, p.sl, p.volume, p.side.sign, spec, rate)
        return total

    def account_payload(self) -> dict[str, Any]:
        a = self.account
        if a is None:
            return {}
        risk = self.open_risk()
        cap = a.equity * D(self.cfg.max_portfolio_risk_pct) / 100
        g = self.guardian.status(self.broker.now())
        return {
            **a.to_dict(),
            "open_risk": str(risk.quantize(D("0.01"))),
            "risk_cap": str(cap.quantize(D("0.01"))),
            "free_risk": str(max(ZERO, cap - risk).quantize(D("0.01"))),
            "day_pnl": g["day_pnl"],
            "day_pnl_pct": g["day_pnl_pct"],
        }

    def status_payload(self) -> dict[str, Any]:
        now = self.broker.now()
        gstate = self.guardian.state(now)
        status = self.status
        if self.guardian.killed:
            status = "killed"
        elif gstate is not GuardState.ACTIVE:
            status = "paused"
        elif self.status == "running" and self.warming_up:
            status = "warming_up"
        warm_left = (
            0
            if self.started_mono is None
            else max(0, int(self.s.WARMUP_SECONDS - (time.monotonic() - self.started_mono)))
        )
        return {
            "status": status,
            "mode": self.cfg.mode,
            "demo": self.broker.is_demo,
            "demo_mode_setting": self.s.DEMO_MODE,
            "broker": self.broker.name,
            "connected": self.connected,
            "latency_ms": self.latency_ms,
            "warmup_left": warm_left,
            "last_cycle": self.last_cycle,
            "errors": self.errors,
            "error": self.error,
            "kill_switch": self.kill.info(),
            "guardian": self.guardian.status(now),
            "config": asdict(self.cfg),
            "server_time": now.isoformat(),
            "timeframe": self.s.TRADING_TIMEFRAME,
            "htf": self.s.HIGHER_TIMEFRAME,
            "deck_state": self.deck.state.value,
            "market": self.market_info(),
        }

    async def _publish_status(self) -> None:
        await self.bus.publish("bot", self.status_payload())
        await self.bus.publish("deck", self.deck.to_dict())

    # ── flight deck helpers ──────────────────────────────────────
    def _data_fresh(self) -> bool:
        market = getattr(self.broker, "market", None)
        if market is not None:
            return bool(market.fresh())
        return time.monotonic() - self._last_tick_ok < MARKET_STALE_SEC

    def _deck_risk(self, p: Proposal, decision: Decision) -> None:
        if decision.approved:
            self.deck.try_fire(Event.RISK_APPROVED, symbol=p.symbol)
            self.deck.agent(
                "risk", "ok", "approved", audit=True, symbol=p.symbol, risk_pct=str(decision.risk_pct)
            )
        else:
            rej = decision.rejection
            self.deck.try_fire(Event.RISK_REJECTED, symbol=p.symbol)
            self.deck.agent(
                "risk",
                "blocked",
                "rejected",
                audit=True,
                symbol=p.symbol,
                check=rej.code if rej else "unknown",
            )

    def _sync_setups(self) -> None:
        """Tell the deck about the best current setup; in "asks first" mode it waits for the user."""
        best = max(self._setups.values(), key=lambda s: s.confidence, default=None)
        if best is None:
            self.deck.agent("analysis", "ok", "scanning", n=len(self.cfg.symbols))
            self.deck.try_fire(Event.APPROVAL_EXPIRED)
            return
        params = {"symbol": best.symbol, "side": best.side.value, "confidence": best.confidence}
        if self.deck.agents["analysis"].params != params:
            self.deck.agent("analysis", "ok", "setup", audit=True, **params)
        if self.cfg.mode == "signals" and self.deck.can_open():
            self.deck.try_fire(Event.SETUP_FOUND, **params)
            self.deck.try_fire(Event.NEEDS_APPROVAL, **params)

    async def resume_safe_mode(self, user_id: int | None) -> bool:
        before = self.deck.state
        ok = self.deck.leave_safe_mode("user")
        await self._on_deck_change(before, user_id)
        return ok

    async def _on_deck_change(self, before: State, user_id: int | None = None) -> None:
        after = self.deck.state
        if after is before:
            return
        if after is State.SAFE_MODE:
            fault = self.deck.fault or {}
            with contextlib.suppress(Exception):
                await self.journal.audit("safe_mode_on", user_id, fault)
            await self.notify("critical", "safe_mode_on", {"reason": fault.get("reason", "")})
        elif before is State.SAFE_MODE:
            with contextlib.suppress(Exception):
                await self.journal.audit("safe_mode_off", user_id, {"to": after.value})
            await self.notify("info", "safe_mode_off", {})
        await self._publish_status()

    async def _publish_tickers(self) -> None:
        out: dict[str, Any] = {}
        for spec in self.broker.symbols():
            try:
                t = await self.broker.get_ticker(spec.symbol)
            except Exception:
                continue
            ref = self._day_ref(spec.symbol)
            mid = t.mid
            out[spec.symbol] = {
                "bid": str(t.bid),
                "ask": str(t.ask),
                "mid": str(mid),
                "spread": str(t.spread),
                "change_pct": round(float((mid - ref) / ref * 100), 3) if ref else 0.0,
                "time": int(t.time.timestamp()),
            }
        self.tickers = out
        if out:
            self._last_tick_ok = time.monotonic()
        await self.bus.publish("tickers", out)

    def _day_ref(self, symbol: str) -> Decimal | None:
        if isinstance(self.broker, PaperBroker):
            cs = self.broker.sim.candles(symbol, "1h", 24)
            return D(cs[0].open) if cs else None
        ctx = self.contexts.get(symbol)
        if ctx is not None and len(ctx.htf) >= 24:
            return D(float(ctx.htf["open"].iloc[-24]))
        return None
