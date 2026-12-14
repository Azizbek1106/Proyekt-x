"""Top-level pure analysis: MarketContext → signals + everything the chart needs to draw."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.analysis import levels as lv
from app.analysis.agents import CouncilDecision, convene
from app.analysis.confluence import rsi_divergence, score
from app.analysis.context import MarketContext
from app.analysis.explain import render_all, term
from app.analysis.report import trader_report
from app.analysis.smc import premium_discount
from app.analysis.strategies import REGISTRY, Strategy
from app.domain.types import Reason, Signal


@dataclass(slots=True)
class AnalysisResult:
    symbol: str
    timeframe: str
    time: int
    signals: list[Signal] = field(default_factory=list)
    payload: dict[str, Any] = field(default_factory=dict)
    council: CouncilDecision | None = None

    @property
    def best(self) -> Signal | None:
        return self.signals[0] if self.signals else None


def generate_signals(ctx: MarketContext, strategies: list[Strategy] | None = None) -> list[Signal]:
    strategies = strategies if strategies is not None else list(REGISTRY.values())
    out: list[Signal] = []
    for strat in strategies:
        setup = strat.setup(ctx)
        if setup is None:
            continue
        sig = score(setup, strat, ctx)
        assert sig.candle_time <= ctx.time.to_pydatetime(), "lookahead: signal from the future"
        out.append(sig)
    out.sort(key=lambda s: s.confidence, reverse=True)
    return out


def _f(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def analyze(ctx: MarketContext, strategies: list[Strategy] | None = None) -> AnalysisResult:
    signals = generate_signals(ctx, strategies)
    council = convene(ctx)
    df = ctx.df
    idx = pd.DatetimeIndex(df.index)
    r = ctx.last
    pd_zone = premium_discount(ctx.swings, ctx.close)
    summary_reasons = [Reason("regime", {"regime": ctx.regime})]
    if pd_zone:
        summary_reasons.append(Reason("premium_discount", {"zone": str(pd_zone["zone"])}))
    div = rsi_divergence(ctx)
    if div:
        summary_reasons.append(Reason("divergence", {"direction": div}))

    payload: dict[str, Any] = {
        "symbol": ctx.symbol,
        "timeframe": ctx.timeframe,
        "time": int(ctx.time.timestamp()),
        "price": ctx.close,
        "regime": ctx.regime,
        "regime_label": {lang: term(ctx.regime, lang) for lang in ("uz", "ru", "en")},
        "htf_bias": ctx.htf_bias,
        "structure": ctx.structure,
        "indicators": {
            k: _f(r.get(k))
            for k in (
                "ema9",
                "ema21",
                "ema50",
                "ema200",
                "rsi",
                "macd",
                "macd_signal",
                "macd_hist",
                "atr",
                "bb_upper",
                "bb_mid",
                "bb_lower",
                "stoch_k",
                "stoch_d",
                "adx",
                "plus_di",
                "minus_di",
            )
        },
        "levels": [lvl.to_dict(idx) for lvl in ctx.levels],
        "zones": [z.to_dict(idx) for z in ctx.zones],
        "patterns": [p.to_dict(idx) for p in ctx.chart_patterns],
        "candle_patterns": [
            {"name": p.name, "direction": p.direction, "time": int(idx[p.idx].timestamp())}
            for p in ctx.candle_patterns
        ],
        "structure_breaks": [
            {"kind": b.kind, "direction": b.direction, "level": b.level, "time": int(idx[b.idx].timestamp())}
            for b in ctx.breaks[-6:]
        ],
        "sweeps": [
            {"direction": s.direction, "level": s.level, "time": int(idx[s.idx].timestamp())}
            for s in ctx.sweeps[-5:]
        ],
        "premium_discount": pd_zone,
        "volume_profile": lv.volume_profile(df.iloc[-200:]),
        "summary": render_all(summary_reasons),
        "signals": [
            {
                **s.to_dict(),
                "explanation": render_all(s.reasons),
                "council_agrees": council.agrees(s.side.value),
            }
            for s in signals
        ],
        "council": council.to_dict(),
        "report": trader_report(ctx, signals, council),
    }
    return AnalysisResult(ctx.symbol, ctx.timeframe, payload["time"], signals, payload, council)
