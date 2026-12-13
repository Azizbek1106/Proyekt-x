from __future__ import annotations

from decimal import Decimal as D

import pytest

from app.analysis.context import MarketContext
from app.analysis.strategies import REGISTRY, Setup, Strategy
from app.backtest.engine import BacktestConfig, run_backtest
from app.domain.types import Side
from app.market.specs import spec_for


@pytest.fixture(scope="module")
def data(sim):  # type: ignore[no-untyped-def]
    return sim.candles("BTCUSDT", "15m", 1200), sim.candles("BTCUSDT", "1h", 500)


def test_backtest_runs_and_is_deterministic(data) -> None:  # type: ignore[no-untyped-def]
    ltf, htf = data
    cfg = BacktestConfig("BTCUSDT", min_confidence=40)
    a = run_backtest(ltf, htf, spec_for("BTCUSDT"), cfg)
    b = run_backtest(ltf, htf, spec_for("BTCUSDT"), cfg)
    assert a.metrics == b.metrics
    m = a.metrics
    for key in (
        "trades",
        "win_rate",
        "profit_factor",
        "max_drawdown_pct",
        "gate",
        "eligible_for_live",
        "walk_forward",
    ):
        assert key in m
    for t in a.trades:
        assert t.entry_time <= t.exit_time
        assert t.risk <= D(1000) * D("0.0101") * 2  # never more than ~risk% of a doubled account


class AlwaysBuy(Strategy):
    name = "always_buy_test"
    regimes = frozenset({"trending_up", "trending_down", "ranging", "volatile"})

    def setup(self, ctx: MarketContext) -> Setup | None:
        a = ctx.atr
        return Setup(Side.BUY, ctx.close, ctx.close - 1.5 * a, ctx.close + 3 * a, 40)


def test_entries_fill_on_next_bar_open(data, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    ltf, htf = data
    monkeypatch.setitem(REGISTRY, AlwaysBuy.name, AlwaysBuy())
    res = run_backtest(
        ltf,
        htf,
        spec_for("BTCUSDT"),
        BacktestConfig("BTCUSDT", strategies=[AlwaysBuy.name], min_confidence=0),
    )
    assert res.trades
    opens = {c.time: c.open for c in ltf}
    spec = spec_for("BTCUSDT")
    for t in res.trades:
        o = opens[t.entry_time]  # entry time is exactly a candle open time (the NEXT candle)
        assert abs(float(t.entry) - o) <= float(spec.typical_spread / 2 + spec.tick_size * 2) + 0.01


def test_costs_make_random_entries_lose(data, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Sanity: a strategy with no edge must not look profitable after costs (simulator is a random walk)."""
    ltf, htf = data
    monkeypatch.setitem(REGISTRY, AlwaysBuy.name, AlwaysBuy())
    cfg = BacktestConfig("BTCUSDT", strategies=[AlwaysBuy.name], min_confidence=0)
    res = run_backtest(ltf, htf, spec_for("BTCUSDT"), cfg)
    assert res.metrics["eligible_for_live"] is False
