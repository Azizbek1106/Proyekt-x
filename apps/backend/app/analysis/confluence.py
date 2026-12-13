"""Confluence scoring: turns a strategy Setup into a Signal with a 0–100 confidence.

Formula (each component is reported in `score_breakdown`):
  setup      0..40   strategy's own quality score
  htf        −15/0/+15  higher-timeframe bias against / neutral / aligned
  regime     −10/0/+15  volatile & not designed for it / neutral / strategy suits current regime
  momentum   0..10   RSI on the right side of 50 (+5), MACD histogram agrees (+5), matching RSI divergence (+5), capped 10
  volume     0/5/10  last volume ≥ 1.0× / ≥ 1.2× its 20-bar average
  levels     −10..+10  entry near a supporting level/zone (+10); opposing level before 1R (−10)
  candle     0/5     confirming candle pattern on the last candle
  confidence = clamp(sum, 0, 100)
"""

from __future__ import annotations

import math

from app.analysis.context import MarketContext
from app.analysis.levels import nearest_level
from app.analysis.strategies.base import Setup, Strategy
from app.domain.types import Reason, Side, Signal


def rsi_divergence(ctx: MarketContext) -> str | None:
    """Bullish: price lower low but RSI higher low on the last two confirmed swing lows (mirror for bearish)."""
    rsi = ctx.df["rsi"].to_numpy()
    lows = [s for s in ctx.swings if s.kind == "low"][-2:]
    highs = [s for s in ctx.swings if s.kind == "high"][-2:]
    if len(lows) == 2 and ctx.i - lows[1].idx <= 15:
        a, b = lows
        if b.price < a.price and rsi[b.idx] > rsi[a.idx]:
            return "bullish"
    if len(highs) == 2 and ctx.i - highs[1].idx <= 15:
        a, b = highs
        if b.price > a.price and rsi[b.idx] < rsi[a.idx]:
            return "bearish"
    return None


def score(setup: Setup, strategy: Strategy, ctx: MarketContext) -> Signal:
    reasons: list[Reason] = list(setup.reasons)
    side = setup.side
    want = "bullish" if side is Side.BUY else "bearish"
    bd: dict[str, int] = {"setup": max(0, min(40, setup.base_score))}

    # higher timeframe
    if ctx.htf_bias == want:
        bd["htf"] = 15
        reasons.append(Reason("htf_aligned", {"bias": ctx.htf_bias}))
    elif ctx.htf_bias == "neutral":
        bd["htf"] = 0
    else:
        bd["htf"] = -15
        reasons.append(Reason("htf_against", {"bias": ctx.htf_bias}))

    # regime
    reasons.append(Reason("regime", {"regime": ctx.regime}))
    if ctx.regime in strategy.regimes:
        bd["regime"] = 15
    elif ctx.regime == "volatile":
        bd["regime"] = -10
        reasons.append(Reason("regime_mismatch", {"regime": ctx.regime}))
    else:
        bd["regime"] = 0
        reasons.append(Reason("regime_mismatch", {"regime": ctx.regime}))

    # momentum
    r = ctx.last
    mom = 0
    rsi_v = float(r["rsi"])
    if not math.isnan(rsi_v) and ((side is Side.BUY and rsi_v > 50) or (side is Side.SELL and rsi_v < 50)):
        mom += 5
        reasons.append(Reason("rsi", {"value": round(rsi_v, 1)}))
    hist = float(r["macd_hist"])
    if not math.isnan(hist) and hist * side.sign > 0:
        mom += 5
        reasons.append(Reason("macd_confirms"))
    div = rsi_divergence(ctx)
    if div == want:
        mom += 5
        reasons.append(Reason("divergence", {"direction": div}))
    bd["momentum"] = min(10, mom)

    # volume
    vs = float(r["vol_sma20"])
    ratio = float(r["volume"]) / vs if vs > 0 else 0.0
    bd["volume"] = 10 if ratio >= 1.2 else 5 if ratio >= 1.0 else 0
    if ratio >= 1.2:
        reasons.append(Reason("volume_confirms", {"ratio": round(ratio, 1)}))

    # levels / zones
    lv_score = 0
    a = ctx.atr
    support_kind = "support" if side is Side.BUY else "resistance"
    near = nearest_level(ctx.levels, setup.entry + side.sign * 1e-12, support_kind)
    if near and abs(setup.entry - near.price) <= 0.6 * a and near.touches >= 2:
        lv_score += 10
        reasons.append(Reason("level_confluence", {"price": near.price, "touches": near.touches}))
    opp_kind = "resistance" if side is Side.BUY else "support"
    opp = nearest_level(ctx.levels, setup.entry, opp_kind)
    one_r = abs(setup.entry - setup.sl)
    if opp and abs(opp.price - setup.entry) < one_r and opp.touches >= 2:
        lv_score -= 10
        reasons.append(Reason("opposing_level", {"price": opp.price}))
    bd["levels"] = lv_score

    # candle confirmation
    pats = [p for p in ctx.candle_patterns if p.idx == ctx.i and p.direction == want]
    bd["candle"] = 5 if pats else 0
    if pats:
        reasons.append(Reason("candle_pattern", {"name": pats[0].name}))

    confidence = max(0, min(100, sum(bd.values())))
    sig = Signal(
        symbol=ctx.symbol,
        timeframe=ctx.timeframe,
        side=side,
        entry=setup.entry,
        sl=setup.sl,
        tp=setup.tp,
        confidence=int(confidence),
        strategy=strategy.name,
        candle_time=ctx.time.to_pydatetime(),
        score_breakdown=bd,
    )
    reasons.append(Reason("sl_tp", {"sl": setup.sl, "tp": setup.tp, "rr": round(sig.rr, 2)}))
    sig.reasons = reasons
    return sig
