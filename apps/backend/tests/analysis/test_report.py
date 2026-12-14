from __future__ import annotations

import random

import pytest

from app.analysis.agents import convene
from app.analysis.analyzer import analyze, generate_signals
from app.analysis.explain import TEMPLATES
from app.analysis.report import SECTIONS, trader_report
from tests.analysis.test_agents import ctx_for, trend


def _all_lines(report: dict) -> list[str]:  # type: ignore[type-arg]
    lines = [*report["headline"]["uz"], *report["headline"]["ru"], *report["headline"]["en"]]
    for s in report["sections"]:
        for lang in ("uz", "ru", "en"):
            lines += s["lines"][lang]
    return lines


@pytest.mark.parametrize("direction", [1, -1])
def test_report_reads_the_market_top_down_in_three_languages(direction: int) -> None:
    ctx = ctx_for(trend(direction))
    rep = trader_report(ctx, generate_signals(ctx), convene(ctx))
    assert [s["key"] for s in rep["sections"]] == list(SECTIONS)
    for s in rep["sections"]:
        assert all(s["lines"][lang] for lang in ("uz", "ru", "en")), s["key"]
    for line in _all_lines(rep):
        assert line and "{" not in line and not line.startswith("rp_"), line
    bias = rep["sections"][0]["lines"]["en"][0]
    assert ("bullish" if direction == 1 else "bearish") in bias


def test_scenarios_have_triggers_on_both_sides_of_price() -> None:
    ctx = ctx_for(trend(1))
    rep = trader_report(ctx, generate_signals(ctx), convene(ctx))
    scen = next(s for s in rep["sections"] if s["key"] == "scenarios")["lines"]["en"]
    assert scen[0].startswith("Bull case") and scen[1].startswith("Bear case")
    assert len(scen) == 3  # + which case the agents favour


def test_plan_follows_the_council_or_says_wait() -> None:
    for seed in range(4):
        ctx = ctx_for(trend(1 if seed % 2 else -1, seed=seed))
        council = convene(ctx)
        signals = generate_signals(ctx)
        rep = trader_report(ctx, signals, council)
        plan_lines = rep["sections"][-1]["lines"]["en"]
        if rep["plan"] is None:
            assert "wait" in plan_lines[0].lower()
        else:
            assert council.agrees(rep["plan"]["side"])
            assert rep["plan"]["sl"] != rep["plan"]["entry"]  # never without a stop-loss
            assert "not a guarantee" in plan_lines[1]


def test_choppy_market_waits() -> None:
    rnd = random.Random(11)
    closes = [100 + rnd.uniform(-0.4, 0.4) for _ in range(400)]
    ctx = ctx_for(closes)
    rep = trader_report(ctx, [], convene(ctx))
    assert rep["plan"] is None
    assert rep["sections"][-1]["lines"]["en"][0].lower().startswith(("no quality setup", "volatility"))


def test_analysis_payload_carries_the_report_and_templates_exist() -> None:
    res = analyze(ctx_for(trend(1)))
    rep = res.payload["report"]
    assert rep["stance"] in ("buy", "sell", "wait")
    keys = {k for k in TEMPLATES if k.startswith("rp_")}
    assert len(keys) >= 20
