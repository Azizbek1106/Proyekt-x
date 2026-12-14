"""AI agent council: 15 specialist agents read the same closed candles and vote BUY / SELL / WAIT.

Every agent is a pure function of a MarketContext (closed candles only, no side effects), so the
council is deterministic and testable. Agents that read the same kind of information belong to one
*family* and the family speaks with one voice (the mean of its agents): three momentum oscillators
cannot outvote the trend. The volatility agent votes no direction; it can only veto.

The council decides the direction. A strategy still has to supply a concrete plan (entry, stop-loss,
take-profit), and the Risk Officer still has the last word on every order.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.analysis.confluence import rsi_divergence
from app.analysis.context import MarketContext
from app.analysis.explain import render
from app.analysis.indicators import vwap
from app.analysis.levels import nearest_level
from app.domain.types import Reason

BUY, SELL, WAIT = "buy", "sell", "wait"

# family → weight in the final decision (sum is normalised)
FAMILY_WEIGHTS: dict[str, float] = {
    "trend": 1.5,
    "momentum": 1.0,
    "reversion": 0.75,
    "breakout": 1.0,
    "levels": 1.0,
    "patterns": 0.5,
    "volume": 0.75,
}
THRESHOLD = 0.2  # |score| below this → WAIT
FULL_CONFIDENCE = 0.6  # |score| at which confidence reaches 100


@dataclass(slots=True, frozen=True)
class Vote:
    agent: str
    family: str
    stance: str  # buy | sell | wait
    strength: float  # 0..1
    reason: Reason
    veto: bool = False

    @property
    def score(self) -> float:
        return self.strength if self.stance == BUY else -self.strength if self.stance == SELL else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "family": self.family,
            "stance": self.stance,
            "strength": round(self.strength, 2),
            "veto": self.veto,
            "reason": {lang: render(self.reason, lang) for lang in ("uz", "ru", "en")},
        }


@dataclass(slots=True)
class CouncilDecision:
    stance: str
    score: float  # −1 (strong sell) … +1 (strong buy)
    confidence: int  # 0..100
    agreement: float  # share of the agents that took a side and chose the final one
    votes: list[Vote] = field(default_factory=list)
    families: dict[str, float] = field(default_factory=dict)
    vetoed: bool = False

    def agrees(self, side: str) -> bool:
        return not self.vetoed and self.stance == side

    def to_dict(self) -> dict[str, Any]:
        return {
            "stance": self.stance,
            "score": round(self.score, 3),
            "confidence": self.confidence,
            "agreement": round(self.agreement, 2),
            "vetoed": self.vetoed,
            "families": {k: round(v, 3) for k, v in self.families.items()},
            "votes": [v.to_dict() for v in self.votes],
        }


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _num(row: pd.Series, key: str) -> float:
    v: Any = row.get(key)
    try:
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def _wait(agent: str, family: str, key: str, **params: Any) -> Vote:
    return Vote(agent, family, WAIT, 0.0, Reason(key, params))


# ── trend family ─────────────────────────────────────────────────────
def trend_agent(ctx: MarketContext) -> Vote:
    r = ctx.last
    c, e21, e50, adx = ctx.close, _num(r, "ema21"), _num(r, "ema50"), _num(r, "adx")
    strength = _clamp((adx if not math.isnan(adx) else 20.0) / 40.0, 0.3, 1.0)
    params = {"adx": round(adx, 1) if not math.isnan(adx) else 0}
    if c > e21 > e50:
        return Vote("trend", "trend", BUY, strength, Reason("agent_trend_up", params))
    if c < e21 < e50:
        return Vote("trend", "trend", SELL, strength, Reason("agent_trend_down", params))
    return _wait("trend", "trend", "agent_trend_mixed", **params)


def htf_agent(ctx: MarketContext) -> Vote:
    if ctx.htf_bias == "bullish":
        return Vote("htf", "trend", BUY, 0.8, Reason("agent_htf", {"bias": "bullish"}))
    if ctx.htf_bias == "bearish":
        return Vote("htf", "trend", SELL, 0.8, Reason("agent_htf", {"bias": "bearish"}))
    return _wait("htf", "trend", "agent_htf", bias="neutral")


def structure_agent(ctx: MarketContext) -> Vote:
    last = ctx.breaks[-1] if ctx.breaks else None
    recent = last is not None and ctx.i - last.idx <= 20
    if last is not None and recent and last.kind == "choch":
        side = BUY if last.direction == "bullish" else SELL
        return Vote("structure", "trend", side, 0.7, Reason("agent_choch", {"direction": last.direction}))
    if ctx.structure in ("up", "down"):
        side = BUY if ctx.structure == "up" else SELL
        confirmed = (
            last is not None
            and recent
            and last.kind == "bos"
            and (last.direction == "bullish") == (side == BUY)
        )
        key = "agent_structure_bos" if confirmed else "agent_structure"
        direction = "bullish" if side == BUY else "bearish"
        return Vote(
            "structure", "trend", side, 0.8 if confirmed else 0.55, Reason(key, {"direction": direction})
        )
    return _wait("structure", "trend", "agent_structure_range")


# ── momentum family ──────────────────────────────────────────────────
def rsi_agent(ctx: MarketContext) -> Vote:
    v = _num(ctx.last, "rsi")
    if math.isnan(v):
        return _wait("rsi", "momentum", "agent_no_data")
    p = {"value": round(v, 1)}
    if v > 75:
        return _wait("rsi", "momentum", "agent_rsi_stretched", **p)
    if v < 25:
        return _wait("rsi", "momentum", "agent_rsi_stretched", **p)
    if v >= 55:
        return Vote("rsi", "momentum", BUY, _clamp((v - 50) / 25, 0.2), Reason("agent_rsi_bull", p))
    if v <= 45:
        return Vote("rsi", "momentum", SELL, _clamp((50 - v) / 25, 0.2), Reason("agent_rsi_bear", p))
    return _wait("rsi", "momentum", "agent_rsi_neutral", **p)


def macd_agent(ctx: MarketContext) -> Vote:
    h = ctx.df["macd_hist"]
    if len(h) < 2 or math.isnan(float(h.iloc[-1])) or math.isnan(float(h.iloc[-2])):
        return _wait("macd", "momentum", "agent_no_data")
    now, prev = float(h.iloc[-1]), float(h.iloc[-2])
    if now > 0:
        return Vote(
            "macd",
            "momentum",
            BUY,
            0.7 if now >= prev else 0.35,
            Reason("agent_macd", {"direction": "bullish"}),
        )
    if now < 0:
        return Vote(
            "macd",
            "momentum",
            SELL,
            0.7 if now <= prev else 0.35,
            Reason("agent_macd", {"direction": "bearish"}),
        )
    return _wait("macd", "momentum", "agent_macd", direction="neutral")


def stochastic_agent(ctx: MarketContext) -> Vote:
    k, d = ctx.df["stoch_k"], ctx.df["stoch_d"]
    if len(k) < 4 or math.isnan(float(k.iloc[-1])) or math.isnan(float(d.iloc[-1])):
        return _wait("stochastic", "momentum", "agent_no_data")
    kv, dv = float(k.iloc[-1]), float(d.iloc[-1])
    p = {"k": round(kv, 1)}
    from_low = float(k.iloc[-4:].min()) < 20
    from_high = float(k.iloc[-4:].max()) > 80
    if kv > dv and kv < 80:
        return Vote("stochastic", "momentum", BUY, 0.8 if from_low else 0.45, Reason("agent_stoch_up", p))
    if kv < dv and kv > 20:
        return Vote("stochastic", "momentum", SELL, 0.8 if from_high else 0.45, Reason("agent_stoch_down", p))
    return _wait("stochastic", "momentum", "agent_stoch_flat", **p)


def divergence_agent(ctx: MarketContext) -> Vote:
    div = rsi_divergence(ctx)
    if div == "bullish":
        return Vote("divergence", "momentum", BUY, 0.7, Reason("divergence", {"direction": div}))
    if div == "bearish":
        return Vote("divergence", "momentum", SELL, 0.7, Reason("divergence", {"direction": div}))
    return _wait("divergence", "momentum", "agent_no_divergence")


# ── mean reversion ───────────────────────────────────────────────────
def reversion_agent(ctx: MarketContext) -> Vote:
    if ctx.regime != "ranging":
        return _wait("reversion", "reversion", "agent_reversion_off", regime=ctx.regime)
    r = ctx.last
    lo, hi, rsi = _num(r, "bb_lower"), _num(r, "bb_upper"), _num(r, "rsi")
    low, high, c = float(r["low"]), float(r["high"]), ctx.close
    if low <= lo and c > lo and rsi < 40:
        return Vote("reversion", "reversion", BUY, 0.7, Reason("range_reversion", {"band": "lower"}))
    if high >= hi and c < hi and rsi > 60:
        return Vote("reversion", "reversion", SELL, 0.7, Reason("range_reversion", {"band": "upper"}))
    return _wait("reversion", "reversion", "agent_reversion_mid")


# ── breakout ─────────────────────────────────────────────────────────
def breakout_agent(ctx: MarketContext) -> Vote:
    df = ctx.df
    if len(df) < 22:
        return _wait("breakout", "breakout", "agent_no_data")
    box = df.iloc[-21:-1]
    hh, ll = float(box["high"].max()), float(box["low"].min())
    vs = _num(ctx.last, "vol_sma20")
    ratio = float(ctx.last["volume"]) / vs if vs and vs > 0 else 0.0
    p = {"ratio": round(ratio, 1)}
    if ctx.close > hh:
        return Vote(
            "breakout",
            "breakout",
            BUY,
            0.8 if ratio >= 1.2 else 0.45,
            Reason("agent_breakout_up", {**p, "level": hh}),
        )
    if ctx.close < ll:
        return Vote(
            "breakout",
            "breakout",
            SELL,
            0.8 if ratio >= 1.2 else 0.45,
            Reason("agent_breakout_down", {**p, "level": ll}),
        )
    return _wait("breakout", "breakout", "agent_inside_range")


# ── levels family ────────────────────────────────────────────────────
def levels_agent(ctx: MarketContext) -> Vote:
    a, c = ctx.atr, ctx.close
    sup = nearest_level(ctx.levels, c, "support")
    res = nearest_level(ctx.levels, c, "resistance")
    near_sup = sup is not None and c - sup.price <= 0.6 * a and sup.touches >= 2
    near_res = res is not None and res.price - c <= 0.6 * a and res.touches >= 2
    if near_sup and not near_res and sup is not None:
        return Vote(
            "levels",
            "levels",
            BUY,
            0.6,
            Reason("agent_at_support", {"price": sup.price, "touches": sup.touches}),
        )
    if near_res and not near_sup and res is not None:
        return Vote(
            "levels",
            "levels",
            SELL,
            0.6,
            Reason("agent_at_resistance", {"price": res.price, "touches": res.touches}),
        )
    return _wait("levels", "levels", "agent_between_levels")


def smc_agent(ctx: MarketContext) -> Vote:
    c = ctx.close
    live = [z for z in ctx.zones if z.status != "mitigated" and z.bottom <= c <= z.top]
    sweep = ctx.sweeps[-1] if ctx.sweeps and ctx.i - ctx.sweeps[-1].idx <= 10 else None
    for z in sorted(live, key=lambda z: -z.strength):
        side = BUY if z.direction == "bullish" else SELL
        boost = 0.2 if sweep is not None and sweep.direction == z.direction else 0.0
        return Vote(
            "smc",
            "levels",
            side,
            0.6 + boost,
            Reason("agent_in_zone", {"zone": z.type, "direction": z.direction}),
        )
    if sweep is not None:
        side = BUY if sweep.direction == "bullish" else SELL
        return Vote("smc", "levels", side, 0.5, Reason("liquidity_sweep", {"level": sweep.level}))
    return _wait("smc", "levels", "agent_no_zone")


# ── patterns ─────────────────────────────────────────────────────────
def patterns_agent(ctx: MarketContext) -> Vote:
    chart = [
        p for p in ctx.chart_patterns if p.confirmed and p.direction != "neutral" and ctx.i - p.end_idx <= 10
    ]
    if chart:
        p = chart[-1]
        side = BUY if p.direction == "bullish" else SELL
        return Vote("patterns", "patterns", side, 0.7, Reason("agent_chart_pattern", {"name": p.name}))
    candle = [p for p in ctx.candle_patterns if p.idx == ctx.i and p.direction != "neutral"]
    if candle:
        p2 = candle[0]
        side = BUY if p2.direction == "bullish" else SELL
        return Vote("patterns", "patterns", side, 0.5, Reason("candle_pattern", {"name": p2.name}))
    return _wait("patterns", "patterns", "agent_no_pattern")


# ── volume family ────────────────────────────────────────────────────
def volume_agent(ctx: MarketContext) -> Vote:
    df = ctx.df
    if len(df) < 22 or "obv" not in df:
        return _wait("volume", "volume", "agent_no_data")
    slope = float(df["obv"].iloc[-1]) - float(df["obv"].iloc[-21])
    vs = _num(ctx.last, "vol_sma20")
    ratio = float(ctx.last["volume"]) / vs if vs and vs > 0 else 0.0
    body_up = ctx.close > float(ctx.last["open"])
    if slope > 0:
        strong = ratio >= 1.2 and body_up
        return Vote(
            "volume",
            "volume",
            BUY,
            0.7 if strong else 0.4,
            Reason("agent_obv", {"direction": "bullish", "ratio": round(ratio, 1)}),
        )
    if slope < 0:
        strong = ratio >= 1.2 and not body_up
        return Vote(
            "volume",
            "volume",
            SELL,
            0.7 if strong else 0.4,
            Reason("agent_obv", {"direction": "bearish", "ratio": round(ratio, 1)}),
        )
    return _wait("volume", "volume", "agent_obv", direction="neutral", ratio=round(ratio, 1))


def vwap_agent(ctx: MarketContext) -> Vote:
    df = ctx.df.iloc[-300:]
    if float(df["volume"].sum()) <= 0:
        return _wait("vwap", "volume", "agent_no_data")
    vw = vwap(df)
    now, before = float(vw.iloc[-1]), float(vw.iloc[-4]) if len(vw) >= 4 else math.nan
    if math.isnan(now):
        return _wait("vwap", "volume", "agent_no_data")
    p = {"vwap": now}
    rising = not math.isnan(before) and now >= before
    if ctx.close > now:
        return Vote("vwap", "volume", BUY, 0.55 if rising else 0.3, Reason("agent_above_vwap", p))
    if ctx.close < now:
        return Vote("vwap", "volume", SELL, 0.55 if not rising else 0.3, Reason("agent_below_vwap", p))
    return _wait("vwap", "volume", "agent_at_vwap", **p)


# ── risk: volatility guard (veto only) ───────────────────────────────
def volatility_agent(ctx: MarketContext) -> Vote:
    rank = _num(ctx.last, "atr_pct_rank")
    pct = round(rank * 100) if not math.isnan(rank) else 50
    if ctx.regime == "volatile" or (not math.isnan(rank) and rank >= 0.97):
        return Vote("volatility", "risk", WAIT, 0.0, Reason("agent_vol_extreme", {"rank": pct}), veto=True)
    return _wait("volatility", "risk", "agent_vol_ok", rank=pct)


AGENTS: tuple[Callable[[MarketContext], Vote], ...] = (
    trend_agent,
    htf_agent,
    structure_agent,
    rsi_agent,
    macd_agent,
    stochastic_agent,
    divergence_agent,
    reversion_agent,
    breakout_agent,
    levels_agent,
    smc_agent,
    patterns_agent,
    volume_agent,
    vwap_agent,
    volatility_agent,
)


def convene(ctx: MarketContext) -> CouncilDecision:
    """Ask every agent and decide."""
    return decide([agent(ctx) for agent in AGENTS])


def decide(votes: list[Vote]) -> CouncilDecision:
    """Merge each family into one voice (mean of its agents), then weigh the families."""
    families: dict[str, float] = {}
    for fam in FAMILY_WEIGHTS:
        members = [v.score for v in votes if v.family == fam]
        families[fam] = sum(members) / len(members) if members else 0.0
    total_w = sum(FAMILY_WEIGHTS.values())
    score = sum(FAMILY_WEIGHTS[f] * s for f, s in families.items()) / total_w
    vetoed = any(v.veto for v in votes)
    stance = BUY if score >= THRESHOLD else SELL if score <= -THRESHOLD else WAIT
    if vetoed:
        stance = WAIT
    sided = [v for v in votes if v.stance != WAIT]
    agreement = (
        (sum(1 for v in sided if v.stance == stance) / len(sided)) if sided and stance != WAIT else 0.0
    )
    confidence = 0 if stance == WAIT else round(100 * _clamp(abs(score) / FULL_CONFIDENCE))
    return CouncilDecision(stance, score, confidence, agreement, votes, families, vetoed)
