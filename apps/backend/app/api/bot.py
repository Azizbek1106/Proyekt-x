"""Bot control: status, mode, config, kill switch, pre-trade risk preview, manual orders, positions."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.analysis.strategies import REGISTRY
from app.api.deps import (
    EngineDep,
    PrincipalDep,
    SettingsDep,
    TraderDep,
    api_error,
    rate_limit,
    require_recent_mfa_if_real,
)
from app.domain.types import OrderRejected, Side
from app.risk.kelly import kelly
from app.risk.officer import Proposal

router = APIRouter(prefix="/bot", tags=["bot"])


@router.get("/status")
async def status(engine: EngineDep, p: PrincipalDep) -> dict[str, Any]:
    return {
        **engine.status_payload(),
        "account": engine.account_payload(),
        "positions": [x.to_dict() for x in engine.positions],
    }


class ModeIn(BaseModel):
    mode: Literal["off", "signals", "auto"]


@router.post("/mode")
async def set_mode(body: ModeIn, engine: EngineDep, p: TraderDep, settings: SettingsDep) -> dict[str, Any]:
    if body.mode == "auto":
        require_recent_mfa_if_real(p, settings)
    try:
        await engine.set_mode(body.mode, p.id)
    except OrderRejected as e:
        raise api_error(e.code, 409) from e
    return engine.status_payload()


class ConfigIn(BaseModel):
    symbols: list[str] | None = None
    strategies: dict[str, bool] | None = None
    min_confidence: int | None = Field(None, ge=40, le=100)
    risk_per_trade_pct: float | None = Field(None, ge=0.1, le=2.0)
    max_open_positions: int | None = Field(None, ge=1, le=10)
    min_rr: float | None = Field(None, ge=1.0, le=5.0)
    max_portfolio_risk_pct: float | None = Field(None, ge=0.5, le=6.0)
    close_on_kill: bool | None = None
    breakeven: bool | None = None
    partial: bool | None = None
    trailing: bool | None = None
    max_hold_bars: int | None = Field(None, ge=4, le=1000)
    exit_on_opposite_signal: bool | None = None
    use_council: bool | None = None


@router.put("/config")
async def update_config(
    body: ConfigIn, engine: EngineDep, p: TraderDep, settings: SettingsDep
) -> dict[str, Any]:
    require_recent_mfa_if_real(p, settings)
    await engine.update_config(body.model_dump(exclude_none=True), p.id)
    return engine.status_payload()


@router.get("/strategies")
async def strategies(engine: EngineDep, p: PrincipalDep) -> list[dict[str, Any]]:
    return [{**s.info(), "enabled": engine.cfg.strategies.get(name, False)} for name, s in REGISTRY.items()]


class KillIn(BaseModel):
    close_positions: bool | None = None
    reason: str = Field("manual", max_length=200)


@router.post("/kill", dependencies=[rate_limit(10, 60, "kill")])
async def kill(body: KillIn, engine: EngineDep, p: TraderDep) -> dict[str, Any]:
    """Always allowed for traders — a safety action must never be blocked by 2FA friction."""
    res = await engine.engage_kill(f"user:{p.id}", body.reason, body.close_positions, p.id)
    return {**res, "status": engine.status_payload()}


@router.post("/rearm")
async def rearm(engine: EngineDep, p: TraderDep, settings: SettingsDep) -> dict[str, Any]:
    require_recent_mfa_if_real(p, settings)
    await engine.rearm(p.id)
    return engine.status_payload()


class OrderIn(BaseModel):
    symbol: str = Field(max_length=20)
    side: Literal["buy", "sell"]
    sl: Decimal
    tp: Decimal | None = None
    risk_pct: Decimal | None = Field(None, gt=0, le=2)
    volume: Decimal | None = Field(None, gt=0)
    confirm: bool = False


async def _proposal(body: OrderIn, engine: EngineDep) -> Proposal:
    try:
        spec = engine.broker.spec(body.symbol)
        tick = await engine.broker.get_ticker(body.symbol)
    except Exception as e:
        raise api_error("unknown_symbol", 404, symbol=body.symbol) from e
    side = Side(body.side)
    return Proposal(
        body.symbol,
        side,
        tick.price_for(side),
        spec.round_price(body.sl),
        spec.round_price(body.tp) if body.tp is not None else None,
        "manual",
        "manual",
        None,
        body.risk_pct,
        body.volume,
    )


@router.post("/preview", dependencies=[rate_limit(60, 60, "preview")])
async def preview(body: OrderIn, engine: EngineDep, p: PrincipalDep) -> dict[str, Any]:
    prop = await _proposal(body, engine)
    decision = await engine.evaluate_proposal(prop)
    return {"entry": str(prop.entry), **decision.to_dict()}


@router.post("/order", dependencies=[rate_limit(20, 60, "order")])
async def order(body: OrderIn, engine: EngineDep, p: TraderDep, settings: SettingsDep) -> dict[str, Any]:
    if not body.confirm:
        raise api_error("confirmation_required")
    require_recent_mfa_if_real(p, settings)
    prop = await _proposal(body, engine)
    decision, pos = await engine.manual_order(prop, p.id)
    if not decision.approved:
        raise api_error("risk_rejected", 422, decision=decision.to_dict())
    if pos is None:
        raise api_error("broker_rejected", 502)
    return {"position": pos.to_dict(), "decision": decision.to_dict()}


@router.post("/positions/{position_id}/close")
async def close(position_id: str, engine: EngineDep, p: TraderDep) -> dict[str, Any]:
    try:
        deal = await engine.close_position(position_id, p.id)
    except OrderRejected as e:
        raise api_error(e.code, 404) from e
    return {"profit": str(deal.profit), "exit_price": str(deal.exit_price)}


@router.get("/notifications")
async def notifications(engine: EngineDep, p: PrincipalDep) -> list[dict[str, Any]]:
    return list(engine.notifications)


@router.get("/risk")
async def risk(engine: EngineDep, p: PrincipalDep) -> dict[str, Any]:
    from sqlalchemy import select

    from app.core.db import Trade

    async with engine.db.sessionmaker() as s:
        rs = (
            (
                await s.execute(
                    select(Trade.r_multiple).where(Trade.status == "closed", Trade.r_multiple.is_not(None))
                )
            )
            .scalars()
            .all()
        )
    k = kelly([Decimal(r) for r in rs if r is not None])
    lim = engine.officer.limits
    return {
        "guardian": engine.guardian.status(engine.broker.now()),
        "account": engine.account_payload(),
        "correlations": engine.correlations,
        "limits": {
            "risk_per_trade_pct": str(lim.risk_per_trade_pct),
            "effective_risk_pct": str(
                engine.officer.effective_risk_pct(
                    engine.account.equity if engine.account else Decimal(0), None
                ).quantize(Decimal("0.001"))
            ),
            "max_open_positions": lim.max_open_positions,
            "min_rr": str(lim.min_rr),
            "max_portfolio_risk_pct": str(lim.max_portfolio_risk_pct),
            "min_free_margin_pct": str(lim.min_free_margin_pct),
            "max_daily_loss_pct": str(engine.guardian.limits.max_daily_loss_pct),
            "max_weekly_loss_pct": str(engine.guardian.limits.max_weekly_loss_pct),
            "small_account_threshold": str(lim.small_account_threshold),
            "small_account_max_risk_pct": str(lim.small_account_max_risk_pct),
        },
        "kelly": {
            "win_rate": str(k.win_rate.quantize(Decimal("0.001"))),
            "payoff": str(k.payoff.quantize(Decimal("0.01"))),
            "full": str(k.full_kelly.quantize(Decimal("0.001"))),
            "fraction": str(k.fraction.quantize(Decimal("0.001"))),
            "sample": k.sample_size,
            "reliable": k.reliable,
        },
    }


def _keys_configured(s: Any) -> bool:
    """Only whether keys are present — never their values (safety rule 7)."""
    if s.BROKER == "binance":
        return bool(s.BINANCE_API_KEY and s.BINANCE_API_SECRET)
    if s.BROKER == "bybit":
        return bool(s.BYBIT_API_KEY and s.BYBIT_API_SECRET)
    if s.BROKER == "mt5":
        return bool(s.MT5_LOGIN and s.MT5_PASSWORD and s.MT5_SERVER)
    return False


@router.get("/account-setup")
async def account_setup(engine: EngineDep, settings: SettingsDep, p: PrincipalDep) -> dict[str, Any]:
    """What the demo account is, and which steps are still missing before real trading.

    Real trading can't be switched on from the app: the owner sets `DEMO_MODE=false` in `.env` by hand
    (safety rule 2). This endpoint only reports the checklist; it changes nothing.
    """
    import sys

    on_device = sys.platform == "emscripten"
    broker = settings.BROKER
    testnet = {"binance": settings.BINANCE_TESTNET, "bybit": settings.BYBIT_TESTNET}.get(broker)
    steps = [
        {"id": "server", "done": not on_device},
        {"id": "broker", "done": broker != "paper"},
        {"id": "keys", "done": _keys_configured(settings)},
        {"id": "connected", "done": broker != "paper" and engine.connected},
        {"id": "twofa", "done": bool(p.user.totp_enabled)},
        {"id": "real", "done": not settings.DEMO_MODE},
    ]
    return {
        "demo_mode": settings.DEMO_MODE,
        "on_device": on_device,
        "broker": broker,
        "broker_demo": engine.broker.is_demo,
        "connected": engine.connected,
        "testnet": testnet,
        "paper_start_balance": str(settings.PAPER_START_BALANCE),
        "steps": steps,
        "real_ready": all(x["done"] for x in steps),
    }


class MarketSourceIn(BaseModel):
    source: Literal["binance", "sim"]


@router.get("/market")
async def market(engine: EngineDep, settings: SettingsDep, p: PrincipalDep) -> dict[str, Any]:
    """Where prices come from (real exchange or the offline simulator) and whether they are fresh."""
    on_exchange = settings.BROKER != "paper"  # the exchange's own prices are used, not a choice
    return {
        **engine.market_info(),
        "choice": "binance" if on_exchange else settings.MARKET_DATA,
        "can_change": settings.DEVICE_RUNTIME and not on_exchange,
    }


@router.put("/market")
async def set_market(
    body: MarketSourceIn, engine: EngineDep, settings: SettingsDep, p: TraderDep
) -> dict[str, Any]:
    """Phone only: pick the price source for the next start. On a server it is `MARKET_DATA` in `.env`."""
    if not settings.DEVICE_RUNTIME:
        raise api_error("market_source_in_env", 409)
    if settings.BROKER != "paper":
        raise api_error("market_source_broker", 409)
    from app.device import save_device_prefs

    save_device_prefs(settings.DATA_DIR, market_data=body.source)
    await engine.journal.audit("market_source", p.id, {"source": body.source})
    return {"choice": body.source, "restart": body.source != settings.MARKET_DATA}


@router.get("/deck")
async def deck(engine: EngineDep, p: PrincipalDep) -> dict[str, Any]:
    """Flight deck: state machine, the three agents, safe mode and the audit log."""
    return engine.deck.to_dict(audit_limit=100)


@router.post("/safe-mode/resume")
async def resume_safe_mode(engine: EngineDep, p: TraderDep) -> dict[str, Any]:
    if not await engine.resume_safe_mode(p.id):
        raise api_error("not_in_safe_mode", 409)
    return engine.deck.to_dict(audit_limit=100)
