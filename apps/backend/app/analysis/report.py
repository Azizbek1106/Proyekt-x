"""Professional trader-style market report.

Reads the market the way a disciplined discretionary trader does, top-down:
big picture → market structure → key levels → momentum → liquidity → two scenarios with triggers →
a plan (or patience). Pure function over `MarketContext`; every line is a `Reason`, rendered in uz/ru/en.
It describes probabilities, never certainties, and never promises profit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from app.analysis.agents import CouncilDecision
from app.analysis.confluence import rsi_divergence
from app.analysis.context import MarketContext
from app.analysis.explain import render_all
from app.analysis.smc import premium_discount
from app.domain.types import Reason, Signal

SECTIONS = ("bias", "structure", "levels", "momentum", "liquidity", "scenarios", "plan")


@dataclass(slots=True)
class Section:
    key: str
    reasons: list[Reason] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"key": self.key, "lines": render_all(self.reasons)}


def _num(row: Any, key: str) -> float | None:
    v: Any = row.get(key) if hasattr(row, "get") else None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _round(x: float, ref: float) -> float:
    """Round a price to a sensible number of digits for its size."""
    digits = 2 if ref >= 100 else 3 if ref >= 10 else 5
    return round(x, digits)


def _bias(ctx: MarketContext) -> Section:
    r = ctx.last
    out = [Reason("rp_htf", {"bias": ctx.htf_bias})]
    adx = _num(r, "adx")
    strength = "weak" if adx is None or adx < 18 else "moderate" if adx < 25 else "strong"
    out.append(Reason("rp_regime", {"regime": ctx.regime, "strength": strength, "adx": round(adx or 0)}))
    ema200 = _num(r, "ema200")
    if ema200:
        out.append(
            Reason(
                "rp_ema200",
                {"pos": "above" if ctx.close >= ema200 else "below", "ema": _round(ema200, ctx.close)},
            )
        )
    return Section("bias", out)


def _structure(ctx: MarketContext) -> Section:
    out = [Reason(f"rp_structure_{ctx.structure}", {})]
    if ctx.breaks:
        b = ctx.breaks[-1]
        out.append(
            Reason(
                "rp_break", {"kind": b.kind, "direction": b.direction, "level": _round(b.level, ctx.close)}
            )
        )
    pd_zone = premium_discount(ctx.swings, ctx.close)
    if pd_zone:
        out.append(Reason("premium_discount", {"zone": str(pd_zone["zone"])}))
    return Section("structure", out)


def _nearest(ctx: MarketContext) -> tuple[list[float], list[float]]:
    """Resistances above and supports below the price, nearest first."""
    price = ctx.close
    above = sorted({lv.price for lv in ctx.levels if lv.price > price})
    below = sorted({lv.price for lv in ctx.levels if lv.price < price}, reverse=True)
    return above, below


def _levels(ctx: MarketContext, above: list[float], below: list[float]) -> Section:
    atr = ctx.atr or 0.0
    price = ctx.close
    out: list[Reason] = []
    if above:
        out.append(
            Reason(
                "rp_resistance",
                {"price": _round(above[0], price), "atr": round((above[0] - price) / atr, 1) if atr else 0.0},
            )
        )
    if below:
        out.append(
            Reason(
                "rp_support",
                {"price": _round(below[0], price), "atr": round((price - below[0]) / atr, 1) if atr else 0.0},
            )
        )
    if not above and not below:
        out.append(Reason("rp_no_levels", {}))
    fresh = [z for z in ctx.zones if z.status != "mitigated"]
    if fresh:
        z = min(fresh, key=lambda z: min(abs(price - z.top), abs(price - z.bottom)))
        out.append(
            Reason(
                "rp_zone",
                {
                    "direction": z.direction,
                    "type": z.type,
                    "bottom": _round(z.bottom, price),
                    "top": _round(z.top, price),
                },
            )
        )
    return Section("levels", out)


def _momentum(ctx: MarketContext) -> Section:
    r = ctx.last
    out: list[Reason] = []
    rsi = _num(r, "rsi")
    if rsi is not None:
        state = (
            "overbought"
            if rsi >= 70
            else "oversold"
            if rsi <= 30
            else "bullish"
            if rsi >= 55
            else "bearish"
            if rsi <= 45
            else "neutral"
        )
        out.append(Reason("rp_rsi", {"rsi": round(rsi), "state": state}))
    hist = _num(r, "macd_hist")
    if hist is not None:
        out.append(Reason("rp_macd", {"direction": "bullish" if hist >= 0 else "bearish"}))
    div = rsi_divergence(ctx)
    if div:
        out.append(Reason("divergence", {"direction": div}))
    return Section("momentum", out)


def _liquidity(ctx: MarketContext) -> Section:
    if not ctx.sweeps:
        return Section("liquidity", [Reason("rp_no_sweep", {})])
    s = ctx.sweeps[-1]
    key = "rp_sweep_lows" if s.direction == "bullish" else "rp_sweep_highs"
    return Section("liquidity", [Reason(key, {"level": _round(s.level, ctx.close)})])


def _scenarios(
    ctx: MarketContext, above: list[float], below: list[float], council: CouncilDecision | None
) -> Section:
    price, atr = ctx.close, ctx.atr or 0.0
    up1 = above[0] if above else price + 1.5 * atr
    up2 = above[1] if len(above) > 1 else up1 + 2 * atr
    dn1 = below[0] if below else price - 1.5 * atr
    dn2 = below[1] if len(below) > 1 else dn1 - 2 * atr
    out = [
        Reason(
            "rp_bull_case",
            {"trigger": _round(up1, price), "target": _round(up2, price), "invalid": _round(dn1, price)},
        ),
        Reason(
            "rp_bear_case",
            {"trigger": _round(dn1, price), "target": _round(dn2, price), "invalid": _round(up1, price)},
        ),
    ]
    stance = council.stance if council else "wait"
    out.append(
        Reason("rp_favoured_" + ("bull" if stance == "buy" else "bear" if stance == "sell" else "none"), {})
    )
    return Section("scenarios", out)


def _plan(signals: list[Signal], council: CouncilDecision | None) -> tuple[Section, dict[str, Any] | None]:
    agreed = [s for s in signals if council is None or council.agrees(s.side.value)]
    if council is not None and council.vetoed:
        return Section("plan", [Reason("rp_wait_volatile", {})]), None
    if not agreed:
        return Section("plan", [Reason("rp_wait", {})]), None
    s = agreed[0]
    ref = s.entry
    plan = {
        "side": s.side.value,
        "strategy": s.strategy,
        "entry": s.entry,
        "sl": s.sl,
        "tp": s.tp,
        "rr": round(s.rr, 2),
        "confidence": s.confidence,
    }
    reasons = [
        Reason(
            "rp_plan",
            {
                "side": s.side.value,
                "entry": _round(s.entry, ref),
                "sl": _round(s.sl, ref),
                "tp": _round(s.tp, ref),
                "rr": round(s.rr, 1),
            },
        ),
        Reason("rp_risk_first", {}),
    ]
    return Section("plan", reasons), plan


def trader_report(
    ctx: MarketContext, signals: list[Signal], council: CouncilDecision | None
) -> dict[str, Any]:
    above, below = _nearest(ctx)
    plan_section, plan = _plan(signals, council)
    sections = [
        _bias(ctx),
        _structure(ctx),
        _levels(ctx, above, below),
        _momentum(ctx),
        _liquidity(ctx),
        _scenarios(ctx, above, below, council),
        plan_section,
    ]
    stance = council.stance if council else "wait"
    confidence = council.confidence if council else 0
    headline = Reason("rp_headline", {"symbol": ctx.symbol, "stance": stance, "confidence": confidence})
    return {
        "headline": render_all([headline]),
        "stance": stance,
        "confidence": confidence,
        "sections": [s.to_dict() for s in sections],
        "plan": plan,
    }
