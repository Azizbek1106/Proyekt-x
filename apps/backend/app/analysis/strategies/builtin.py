"""Built-in strategies. Entry/exit rules are documented on each class."""

from __future__ import annotations

import math

from app.analysis.candles import has_bearish_confirmation, has_bullish_confirmation
from app.analysis.context import MarketContext
from app.analysis.strategies.base import Setup, Strategy
from app.domain.types import Reason, Side


def _clamp_sl(side: Side, entry: float, sl: float, atr: float, lo: float = 1.0, hi: float = 3.0) -> float:
    """Keep the stop between lo×ATR and hi×ATR from entry."""
    dist = abs(entry - sl)
    dist = min(max(dist, lo * atr), hi * atr)
    return entry - side.sign * dist


class TrendPullback(Strategy):
    """Trend continuation after a pullback to EMA21.

    BUY when: EMA21 > EMA50 (and EMA50 rising), a candle in the last 3 touched EMA21 (low ≤ EMA21 + 0.2×ATR),
    the last candle closed above EMA21 with bullish confirmation, and 40 ≤ RSI ≤ 68.
    SL: below the lowest low of the last 10 candles − 0.2×ATR (clamped to 1–3 ATR). TP: 2R.
    SELL is the mirror image.
    """

    name = "trend_pullback"
    title = {"uz": "Trend bo'yicha qaytish", "ru": "Откат по тренду", "en": "Trend pullback"}
    description = {
        "uz": "Trend yo'nalishida EMA21 ga qaytishdan keyin kirish.",
        "ru": "Вход по тренду после отката к EMA21.",
        "en": "Enter with the trend after a pullback to EMA21.",
    }
    regimes = frozenset({"trending_up", "trending_down"})

    def setup(self, ctx: MarketContext) -> Setup | None:
        df, i, a = ctx.df, ctx.i, ctx.atr
        r = ctx.last
        e21, e50, rsi = float(r["ema21"]), float(r["ema50"]), float(r["rsi"])
        slope = e50 - float(df["ema50"].iloc[i - 5])
        recent = df.iloc[i - 3 : i + 1]
        if e21 > e50 and slope > 0:
            touched = (recent["low"] <= recent["ema21"] + 0.2 * a).any()
            if not (touched and ctx.close > e21 and 40 <= rsi <= 68 and has_bullish_confirmation(df, i)):
                return None
            side = Side.BUY
            raw_sl = float(df["low"].iloc[i - 10 : i + 1].min()) - 0.2 * a
        elif e21 < e50 and slope < 0:
            touched = (recent["high"] >= recent["ema21"] - 0.2 * a).any()
            if not (touched and ctx.close < e21 and 32 <= rsi <= 60 and has_bearish_confirmation(df, i)):
                return None
            side = Side.SELL
            raw_sl = float(df["high"].iloc[i - 10 : i + 1].max()) + 0.2 * a
        else:
            return None
        entry = ctx.close
        sl, tp = self.bracket(side, entry, _clamp_sl(side, entry, raw_sl, a), 2.0)
        depth = abs(entry - e21) / a
        base = 30 + (5 if depth < 0.6 else 0) + (5 if abs(slope) > 0.3 * a else 0)
        return Setup(side, entry, sl, tp, base, [Reason("trend_pullback", {"ema": 21, "price": e21})])


class BreakoutRetest(Strategy):
    """Breakout of the 30-candle range with volume, then a successful retest.

    BUY when: within the last 6 candles a close broke above the prior 30-candle high on volume ≥ 1.3× average,
    the last candle's low came back to within 0.3×ATR of that level, and it closed above the level.
    SL: level − 1×ATR. TP: 2R. SELL is the mirror image.
    """

    name = "breakout_retest"
    title = {"uz": "Yorib o'tish va qayta sinov", "ru": "Пробой и ретест", "en": "Breakout & retest"}
    description = {
        "uz": "Hajm bilan yorilgan daraja qayta sinovdan o'tgach kirish.",
        "ru": "Вход после ретеста уровня, пробитого на объёме.",
        "en": "Enter when a level broken on volume is retested.",
    }
    regimes = frozenset({"trending_up", "trending_down", "volatile"})

    def setup(self, ctx: MarketContext) -> Setup | None:
        df, i, a = ctx.df, ctx.i, ctx.atr
        if i < 45:
            return None
        for k in range(i - 6, i):
            base_win = df.iloc[k - 30 : k]
            hi, lo = float(base_win["high"].max()), float(base_win["low"].min())
            bar = df.iloc[k]
            vol_ok = bar["vol_sma20"] > 0 and bar["volume"] >= 1.3 * bar["vol_sma20"]
            if not vol_ok:
                continue
            ratio = round(float(bar["volume"] / bar["vol_sma20"]), 1)
            last = ctx.last
            if (
                bar["close"] > hi
                and last["low"] <= hi + 0.3 * a
                and last["close"] > hi
                and last["close"] > last["open"]
            ):
                entry = ctx.close
                sl, tp = self.bracket(Side.BUY, entry, _clamp_sl(Side.BUY, entry, hi - a, a), 2.0)
                return Setup(
                    Side.BUY,
                    entry,
                    sl,
                    tp,
                    32,
                    [Reason("breakout", {"level": hi, "ratio": ratio}), Reason("retest", {"level": hi})],
                )
            if (
                bar["close"] < lo
                and last["high"] >= lo - 0.3 * a
                and last["close"] < lo
                and last["close"] < last["open"]
            ):
                entry = ctx.close
                sl, tp = self.bracket(Side.SELL, entry, _clamp_sl(Side.SELL, entry, lo + a, a), 2.0)
                return Setup(
                    Side.SELL,
                    entry,
                    sl,
                    tp,
                    32,
                    [Reason("breakout", {"level": lo, "ratio": ratio}), Reason("retest", {"level": lo})],
                )
        return None


class RangeReversion(Strategy):
    """Mean reversion inside a range.

    BUY when: ADX < 22, previous close below the lower Bollinger band, last close back inside the band
    with bullish confirmation, and RSI(prev) < 35.
    SL: lowest low of the last 5 candles − 0.5×ATR. TP: opposite band. Requires RR ≥ 1.5 (else no trade).
    SELL is the mirror image.
    """

    name = "range_reversion"
    title = {"uz": "Diapazonda qaytish", "ru": "Возврат в диапазоне", "en": "Range reversion"}
    description = {
        "uz": "Flet bozorda Bollinger chegarasidan qaytishda kirish.",
        "ru": "Во флэте — вход на возврате от границы Боллинджера.",
        "en": "In a range, fade moves back inside the Bollinger bands.",
    }
    regimes = frozenset({"ranging"})

    def setup(self, ctx: MarketContext) -> Setup | None:
        df, i, a = ctx.df, ctx.i, ctx.atr
        r, p = ctx.last, df.iloc[i - 1]
        adx = float(r["adx"])
        if math.isnan(adx) or adx >= 22:
            return None
        if (
            p["close"] < p["bb_lower"]
            and r["close"] > r["bb_lower"]
            and p["rsi"] < 35
            and has_bullish_confirmation(df, i)
        ):
            side, band = Side.BUY, "lower"
            sl = float(df["low"].iloc[i - 5 : i + 1].min()) - 0.5 * a
            tp = float(r["bb_upper"])
        elif (
            p["close"] > p["bb_upper"]
            and r["close"] < r["bb_upper"]
            and p["rsi"] > 65
            and has_bearish_confirmation(df, i)
        ):
            side, band = Side.SELL, "upper"
            sl = float(df["high"].iloc[i - 5 : i + 1].max()) + 0.5 * a
            tp = float(r["bb_lower"])
        else:
            return None
        entry = ctx.close
        sl = _clamp_sl(side, entry, sl, a, 0.8, 2.5)
        if abs(tp - entry) < 1.5 * abs(entry - sl):
            return None
        return Setup(
            side,
            entry,
            sl,
            tp,
            28,
            [
                Reason("range_reversion", {"band": band}),
                Reason("rsi_extreme", {"value": round(float(p["rsi"]), 1)}),
            ],
        )


class SMCReversal(Strategy):
    """Smart-money reversal: liquidity sweep → CHoCH → retest of a fresh FVG/order block.

    BUY when: a bullish sweep occurred in the last 20 candles, followed by a bullish CHoCH, and the last candle
    traded into an unmitigated bullish zone and closed above it with bullish confirmation.
    SL: below the sweep extreme − 0.2×ATR (clamped 1–3 ATR). TP: 2.5R. SELL is the mirror image.
    """

    name = "smc_reversal"
    title = {"uz": "SMC qaytish", "ru": "SMC-разворот", "en": "SMC reversal"}
    description = {
        "uz": "Likvidlik yig'ilgach, CHoCH va FVG/Order Block qayta sinovida kirish.",
        "ru": "Снятие ликвидности → CHoCH → ретест FVG/ордер-блока.",
        "en": "Liquidity sweep → CHoCH → retest of an FVG/order block.",
    }
    regimes = frozenset({"ranging", "volatile", "trending_up", "trending_down"})
    experimental = True

    def setup(self, ctx: MarketContext) -> Setup | None:
        df, i, a = ctx.df, ctx.i, ctx.atr
        last = ctx.last
        for direction, side in (("bullish", Side.BUY), ("bearish", Side.SELL)):
            sweep = next(
                (s for s in reversed(ctx.sweeps) if s.direction == direction and s.idx >= i - 20), None
            )
            if not sweep:
                continue
            choch = next(
                (
                    b
                    for b in reversed(ctx.breaks)
                    if b.kind == "choch" and b.direction == direction and sweep.idx < b.idx <= i
                ),
                None,
            )
            if not choch:
                continue
            zone = next(
                (z for z in reversed(ctx.zones) if z.direction == direction and z.idx >= sweep.idx - 3), None
            )
            if not zone:
                continue
            if side is Side.BUY:
                inside = (
                    last["low"] <= zone.top and last["close"] > zone.top and has_bullish_confirmation(df, i)
                )
                raw_sl = sweep.extreme - 0.2 * a
            else:
                inside = (
                    last["high"] >= zone.bottom
                    and last["close"] < zone.bottom
                    and has_bearish_confirmation(df, i)
                )
                raw_sl = sweep.extreme + 0.2 * a
            if not inside:
                continue
            entry = ctx.close
            sl, tp = self.bracket(side, entry, _clamp_sl(side, entry, raw_sl, a), 2.5)
            return Setup(
                side,
                entry,
                sl,
                tp,
                34 + 2 * (zone.strength - 1),
                [
                    Reason("liquidity_sweep", {"level": sweep.level}),
                    Reason("choch", {"level": choch.level}),
                    Reason("zone_retest", {"zone": zone.type, "top": zone.top, "bottom": zone.bottom}),
                ],
            )
        return None


REGISTRY: dict[str, Strategy] = {
    s.name: s for s in (TrendPullback(), BreakoutRetest(), RangeReversion(), SMCReversal())
}
