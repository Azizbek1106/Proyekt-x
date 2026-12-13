from __future__ import annotations

from app.analysis import indicators as ind
from app.analysis.analyzer import analyze, generate_signals
from app.analysis.candles import detect_at
from app.analysis.context import build_context
from app.analysis.explain import render
from app.analysis.smc import fair_value_gaps, structure_breaks
from app.analysis.structure import find_swings, trend_structure
from app.domain.types import Reason
from tests.conftest import make_candles, ohlc


def zigzag(points: list[float], steps: int = 4) -> list[float]:
    out: list[float] = []
    for a, b in zip(points, points[1:], strict=False):
        out += [a + (b - a) * k / steps for k in range(steps)]
    return out + [points[-1]]


def test_swings_are_confirmed_after_right_bars() -> None:
    df = ind.to_frame(make_candles(zigzag([10, 20, 12, 25, 15, 30]), spread=0.1))
    sw = find_swings(df, 3, 3)
    assert sw, "expected swings"
    for s in sw:
        assert s.confirmed_at == s.idx + 3
        assert s.confirmed_at < len(df)


def test_uptrend_structure_and_bos() -> None:
    df = ind.to_frame(make_candles(zigzag([10, 20, 14, 26, 18, 32, 24, 40]), spread=0.1))
    sw = find_swings(df, 3, 3)
    assert trend_structure(sw) == "up"
    breaks = structure_breaks(df, sw)
    assert any(b.kind == "bos" and b.direction == "bullish" for b in breaks)


def test_choch_after_trend_reversal() -> None:
    df = ind.to_frame(make_candles(zigzag([10, 20, 14, 26, 18, 30, 12, 22, 6]), spread=0.1))
    breaks = structure_breaks(df, find_swings(df, 3, 3))
    assert any(b.kind == "choch" and b.direction == "bearish" for b in breaks)


def test_bullish_fvg_detected_and_mitigation() -> None:
    rows = [
        (10, 11, 9.5, 10.5),
        (10.5, 11, 10, 10.8),
        (10.8, 14, 10.8, 13.8),
        (13.8, 15, 12, 14.5),
        (14.5, 15, 13, 14.0),
    ]
    gaps = fair_value_gaps(ind.to_frame(ohlc(rows)))
    bull = [g for g in gaps if g.direction == "bullish"]
    assert bull and bull[0].bottom == 11 and bull[0].top == 12
    assert bull[0].status == "fresh"  # 13 low never reached 12
    rows.append((14.0, 14.2, 10.5, 10.8))  # close back below the gap → mitigated
    gaps = fair_value_gaps(ind.to_frame(ohlc(rows)))
    assert [g for g in gaps if g.direction == "bullish"][0].status == "mitigated"


def test_candle_patterns() -> None:
    df = ind.to_frame(ohlc([(10, 10.2, 9.0, 9.2), (9.1, 10.6, 9.0, 10.5)]))
    names = {p.name for p in detect_at(df, 1)}
    assert "bullish_engulfing" in names
    df = ind.to_frame(ohlc([(10, 10.5, 9.5, 10), (10, 10.1, 8.0, 10.05)]))
    assert {"hammer", "pin_bar"} & {p.name for p in detect_at(df, 1)}


def test_signals_never_from_future(sim) -> None:  # type: ignore[no-untyped-def]
    for sym in ("EURUSD", "BTCUSDT", "USDJPY"):
        ltf = sim.candles(sym, "15m", 1500)
        htf = sim.candles(sym, "1h", 400)
        for end in range(400, 1500, 37):
            ctx = build_context(
                sym, "15m", ltf[end - 300 : end], [c for c in htf if c.time <= ltf[end - 1].time], 0.0
            )
            if ctx is None:
                continue
            for s in generate_signals(ctx):
                assert s.candle_time <= ltf[end - 1].time
                assert 0 <= s.confidence <= 100
                if s.side.value == "buy":
                    assert s.sl < s.entry < s.tp
                else:
                    assert s.tp < s.entry < s.sl
                assert s.rr >= 1.5 - 1e-9


def test_analysis_payload_and_translations(sim) -> None:  # type: ignore[no-untyped-def]
    ctx = build_context("EURUSD", "15m", sim.candles("EURUSD", "15m", 400), sim.candles("EURUSD", "1h", 300))
    assert ctx is not None
    payload = analyze(ctx).payload
    for key in (
        "regime",
        "levels",
        "zones",
        "patterns",
        "summary",
        "signals",
        "indicators",
        "volume_profile",
    ):
        assert key in payload
    assert set(payload["summary"]) == {"uz", "ru", "en"}
    text = render(Reason("sl_tp", {"sl": 1.08, "tp": 1.09, "rr": 2.0}), "uz")
    assert "Stop-loss" in text and "1:2" in text


def test_not_enough_data_returns_none(sim) -> None:  # type: ignore[no-untyped-def]
    assert (
        build_context("EURUSD", "15m", sim.candles("EURUSD", "15m", 50), sim.candles("EURUSD", "1h", 50))
        is None
    )
