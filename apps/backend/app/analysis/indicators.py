"""Technical indicators — pure functions, no lookahead.

Conventions match TradingView where it matters:
- RMA (Wilder) is seeded with the SMA of the first `n` values (ta.rma)
- Bollinger uses population standard deviation (ddof=0, ta.stdev)
- Stochastic(14,3,3) = SMA(raw %K, 3) and %D = SMA(%K, 3)
Warm-up values are NaN (never filled with 0).
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from app.domain.types import Candle


def to_frame(candles: Sequence[Candle]) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "open": [c.open for c in candles],
            "high": [c.high for c in candles],
            "low": [c.low for c in candles],
            "close": [c.close for c in candles],
            "volume": [c.volume for c in candles],
        },
        index=pd.DatetimeIndex([c.time for c in candles], name="time"),
        dtype=float,
    )
    return df


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    """TradingView ta.ema: alpha = 2/(n+1), seeded with SMA(n)."""
    return _seeded_ewm(s, alpha=2.0 / (n + 1), n=n)


def rma(s: pd.Series, n: int) -> pd.Series:
    """Wilder's moving average (ta.rma): alpha = 1/n, seeded with SMA(n)."""
    return _seeded_ewm(s, alpha=1.0 / n, n=n)


def _seeded_ewm(s: pd.Series, alpha: float, n: int) -> pd.Series:
    x = s.to_numpy(dtype=float)
    out = np.full_like(x, np.nan)
    valid = np.flatnonzero(~np.isnan(x))
    if len(valid) < n:
        return pd.Series(out, index=s.index)
    start = valid[0]
    seed_end = start + n - 1
    if np.isnan(x[start : seed_end + 1]).any():
        return pd.Series(out, index=s.index)
    out[seed_end] = x[start : seed_end + 1].mean()
    prev = out[seed_end]
    for i in range(seed_end + 1, len(x)):
        xi = x[i]
        prev = prev if np.isnan(xi) else alpha * xi + (1 - alpha) * prev
        out[i] = prev
    return pd.Series(out, index=s.index)


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [df["high"] - df["low"], (df["high"] - prev_close).abs(), (df["low"] - prev_close).abs()], axis=1
    ).max(axis=1)
    tr.iloc[0] = df["high"].iloc[0] - df["low"].iloc[0]
    return tr


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    return rma(true_range(df), n)


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    avg_gain = rma(gain.iloc[1:], n).reindex(close.index)
    avg_loss = rma(loss.iloc[1:], n).reindex(close.index)
    rs = avg_gain / avg_loss
    out = 100 - 100 / (1 + rs)
    out = out.where(avg_loss != 0, 100.0)
    out = out.where(~((avg_gain == 0) & (avg_loss == 0)), 50.0)
    return out.where(avg_gain.notna())


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = ema(close, fast) - ema(close, slow)
    sig = ema(line, signal)
    return pd.DataFrame({"macd": line, "macd_signal": sig, "macd_hist": line - sig})


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0) -> pd.DataFrame:
    mid = sma(close, n)
    sd = close.rolling(n, min_periods=n).std(ddof=0)
    return pd.DataFrame({"bb_mid": mid, "bb_upper": mid + k * sd, "bb_lower": mid - k * sd})


def stochastic(df: pd.DataFrame, n: int = 14, k_smooth: int = 3, d_smooth: int = 3) -> pd.DataFrame:
    lowest = df["low"].rolling(n, min_periods=n).min()
    highest = df["high"].rolling(n, min_periods=n).max()
    rng = (highest - lowest).replace(0, np.nan)
    raw_k = 100 * (df["close"] - lowest) / rng
    k = sma(raw_k, k_smooth)
    return pd.DataFrame({"stoch_k": k, "stoch_d": sma(k, d_smooth)})


def obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["close"].diff()).fillna(0)
    out: pd.Series = (direction * df["volume"]).cumsum()
    return out


def vwap(df: pd.DataFrame) -> pd.Series:
    """Session VWAP, reset at each UTC day."""
    tp = (df["high"] + df["low"] + df["close"]) / 3
    day = pd.DatetimeIndex(df.index).floor("D")
    pv = (tp * df["volume"]).groupby(day).cumsum()
    vv = df["volume"].groupby(day).cumsum()
    out: pd.Series = pv / vv.replace(0, np.nan)
    return out


def adx(df: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    up = df["high"].diff()
    down = -df["low"].diff()
    plus_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=df.index)
    minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=df.index)
    tr = true_range(df)
    atr_n = rma(tr.iloc[1:], n).reindex(df.index)
    plus_di = 100 * rma(plus_dm.iloc[1:], n).reindex(df.index) / atr_n
    minus_di = 100 * rma(minus_dm.iloc[1:], n).reindex(df.index) / atr_n
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return pd.DataFrame({"plus_di": plus_di, "minus_di": minus_di, "adx": rma(dx, n)})


def compute_all(df: pd.DataFrame) -> pd.DataFrame:
    """Standard indicator set used by strategies and the UI."""
    out = df.copy()
    c = out["close"]
    for n in (9, 21, 50, 200):
        out[f"ema{n}"] = ema(c, n)
    out["sma20"] = sma(c, 20)
    out["rsi"] = rsi(c, 14)
    out["atr"] = atr(out, 14)
    out = out.join(macd(c)).join(bollinger(c)).join(stochastic(out)).join(adx(out))
    out["obv"] = obv(out)
    out["vol_sma20"] = sma(out["volume"], 20)
    out["atr_pct_rank"] = out["atr"].rolling(100, min_periods=20).rank(pct=True)
    return out
