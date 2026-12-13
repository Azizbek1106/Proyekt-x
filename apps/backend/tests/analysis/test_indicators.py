from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from app.analysis import indicators as ind
from tests.conftest import make_candles


@pytest.fixture
def df(sim) -> pd.DataFrame:  # type: ignore[no-untyped-def]
    return ind.to_frame(sim.candles("EURUSD", "15m", 400))


def naive_rma(x: list[float], n: int) -> list[float]:
    out = [math.nan] * len(x)
    out[n - 1] = sum(x[:n]) / n
    for i in range(n, len(x)):
        out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def test_ema_seeded_with_sma() -> None:
    s = pd.Series([1.0, 2, 3, 4, 5, 6, 7, 8])
    e = ind.ema(s, 3)
    assert e.iloc[:2].isna().all()
    assert e.iloc[2] == pytest.approx(2.0)  # SMA of first 3
    assert e.iloc[3] == pytest.approx(0.5 * 4 + 0.5 * 2.0)


def test_rsi_matches_naive_wilder(df: pd.DataFrame) -> None:
    c = df["close"].tolist()
    gains = [max(c[i] - c[i - 1], 0) for i in range(1, len(c))]
    losses = [max(c[i - 1] - c[i], 0) for i in range(1, len(c))]
    ag, al = naive_rma(gains, 14), naive_rma(losses, 14)
    expected = [100 - 100 / (1 + g / lo) for g, lo in zip(ag[13:], al[13:], strict=True)]
    got = ind.rsi(df["close"], 14).iloc[14:].tolist()
    assert got == pytest.approx(expected, rel=1e-9)


def test_rsi_extremes() -> None:
    up = pd.Series(np.arange(1, 40, dtype=float))
    assert ind.rsi(up).iloc[-1] == pytest.approx(100.0)
    flat = pd.Series([5.0] * 40)
    assert ind.rsi(flat).iloc[-1] == pytest.approx(50.0)


def test_atr_matches_naive(df: pd.DataFrame) -> None:
    h, lo, c = df["high"].tolist(), df["low"].tolist(), df["close"].tolist()
    tr = [h[0] - lo[0]] + [
        max(h[i] - lo[i], abs(h[i] - c[i - 1]), abs(lo[i] - c[i - 1])) for i in range(1, len(c))
    ]
    assert ind.atr(df, 14).iloc[13:].tolist() == pytest.approx(naive_rma(tr, 14)[13:], rel=1e-9)


def test_bollinger_population_std() -> None:
    s = pd.Series([float(x) for x in range(1, 21)])
    bb = ind.bollinger(s, 20, 2)
    assert bb["bb_mid"].iloc[-1] == pytest.approx(10.5)
    assert bb["bb_upper"].iloc[-1] - 10.5 == pytest.approx(2 * np.std(np.arange(1, 21), ddof=0))


def test_stochastic_bounds(df: pd.DataFrame) -> None:
    st = ind.stochastic(df).dropna()
    assert ((st >= 0) & (st <= 100)).all().all()


def test_macd_hist_is_line_minus_signal(df: pd.DataFrame) -> None:
    m = ind.macd(df["close"]).dropna()
    assert (m["macd"] - m["macd_signal"] - m["macd_hist"]).abs().max() < 1e-12


def test_vwap_resets_daily() -> None:
    candles = make_candles([100.0 + i for i in range(200)], step_min=15)
    d = ind.to_frame(candles)
    v = ind.vwap(d)
    days = [t.date() for t in d.index]
    first_of_day = np.array([i == 0 or days[i] != days[i - 1] for i in range(len(days))])
    assert first_of_day.sum() >= 2
    tp = (d["high"] + d["low"] + d["close"]) / 3
    assert v[first_of_day].tolist() == pytest.approx(tp[first_of_day].tolist())


def test_no_lookahead_all_indicators(df: pd.DataFrame) -> None:
    """Value at bar k must be identical whether or not future bars exist."""
    full = ind.compute_all(df)
    for k in (150, 250, 330):
        part = ind.compute_all(df.iloc[: k + 1])
        for col in ("ema21", "ema50", "rsi", "atr", "macd_hist", "bb_upper", "stoch_k", "adx", "obv"):
            a, b = full[col].iloc[k], part[col].iloc[-1]
            assert (math.isnan(a) and math.isnan(b)) or a == pytest.approx(b, rel=1e-9), col


def test_warmup_is_nan_not_zero(df: pd.DataFrame) -> None:
    full = ind.compute_all(df)
    assert full["ema200"].iloc[:199].isna().all()
    assert full["rsi"].iloc[:14].isna().all()
