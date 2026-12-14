from __future__ import annotations

import random

import pytest

from app.analysis.agents import AGENTS, BUY, SELL, WAIT, Vote, convene, decide
from app.analysis.analyzer import analyze
from app.analysis.context import MarketContext, build_context
from app.analysis.explain import TEMPLATES
from app.domain.types import Reason
from tests.conftest import make_candles


def trend(direction: int, n: int = 400, seed: int = 3) -> list[float]:
    """A noisy trend with pullbacks: up when direction=1, down when -1."""
    rnd = random.Random(seed)
    x, out = 100.0, []
    for i in range(n):
        x += (
            direction * 0.12
            + rnd.uniform(-0.35, 0.35)
            + (0.25 * direction if i % 9 < 6 else -0.3 * direction)
        )
        out.append(x)
    return out


def ctx_for(closes: list[float]) -> MarketContext:
    ltf = make_candles(closes, step_min=15, spread=0.15)
    htf = make_candles(closes[::4], step_min=60, spread=0.3)
    ctx = build_context("TEST", "15m", ltf, htf)
    assert ctx is not None
    return ctx


def test_every_agent_votes_and_explains_itself_in_three_languages() -> None:
    council = convene(ctx_for(trend(1)))
    assert len(council.votes) == len(AGENTS) >= 14
    assert len({v.agent for v in council.votes}) == len(AGENTS)
    for v in council.votes:
        assert v.stance in (BUY, SELL, WAIT)
        assert 0.0 <= v.strength <= 1.0
        assert v.reason.key in TEMPLATES, v.reason.key
        d = v.to_dict()
        assert all(d["reason"][lang] and "{" not in d["reason"][lang] for lang in ("uz", "ru", "en"))


@pytest.mark.parametrize(("direction", "stance"), [(1, BUY), (-1, SELL)])
def test_clear_trend_gives_matching_decision(direction: int, stance: str) -> None:
    council = convene(ctx_for(trend(direction)))
    trend_vote = next(v for v in council.votes if v.agent == "trend")
    assert trend_vote.stance == stance
    assert council.score * direction > 0
    if not council.vetoed:
        assert council.stance == stance
        assert 0 < council.confidence <= 100
        assert council.agreement > 0.5


def test_extreme_volatility_vetoes_any_trade() -> None:
    ctx = ctx_for(trend(1))
    ctx.regime = "volatile"
    council = convene(ctx)
    assert council.vetoed and council.stance == WAIT and council.confidence == 0
    assert not council.agrees(BUY) and not council.agrees(SELL)


def _v(agent: str, family: str, stance: str, strength: float = 1.0) -> Vote:
    return Vote(agent, family, stance, strength, Reason("agent_no_data"))


def test_one_family_cannot_outvote_the_rest() -> None:
    # four momentum oscillators shout BUY; trend and levels quietly say SELL
    votes = [_v(f"m{i}", "momentum", BUY) for i in range(4)]
    votes += [_v("trend", "trend", SELL), _v("htf", "trend", SELL), _v("levels", "levels", SELL, 0.6)]
    council = decide(votes)
    assert council.stance != BUY
    assert council.families["momentum"] == 1.0


def test_no_opinion_means_wait() -> None:
    council = decide([_v("trend", "trend", WAIT, 0.0), _v("rsi", "momentum", WAIT, 0.0)])
    assert council.stance == WAIT and council.confidence == 0 and council.agreement == 0.0


def test_analysis_payload_carries_the_council() -> None:
    res = analyze(ctx_for(trend(1)))
    assert res.council is not None
    assert res.payload["council"]["stance"] == res.council.stance
    assert len(res.payload["council"]["votes"]) == len(AGENTS)
    for s in res.payload["signals"]:
        assert s["council_agrees"] == res.council.agrees(s["side"])


def test_council_is_deterministic() -> None:
    closes = trend(1)[:380]
    assert convene(ctx_for(closes)).to_dict() == convene(ctx_for(closes)).to_dict()
