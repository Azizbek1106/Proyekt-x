"""AI Coach: rule-based, explainable feedback on the user's own trade history.

Every insight is a machine-readable code + params (rendered to uz/ru/en by the frontend), a level
(good | warn | info) and the sample size it is based on. Insights need a minimum sample; below that
we say so instead of guessing — small samples are mostly noise.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any

from app.services.stats import ClosedPosition

ZERO = Decimal(0)
Q2 = Decimal("0.01")
MIN_TOTAL = 10  # below this: only the "collect more data" note
RELIABLE = 30  # below this: everything is flagged as preliminary
MIN_GROUP = 5  # min trades in a bucket (symbol/strategy/hour) before judging it


@dataclass(slots=True)
class Insight:
    code: str
    level: str  # good | warn | info
    params: dict[str, Any] = field(default_factory=dict)
    sample: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "level": self.level, "params": self.params, "sample": self.sample}


def _expectancy(ps: Sequence[ClosedPosition]) -> Decimal:
    return sum((p.profit for p in ps), ZERO) / len(ps) if ps else ZERO


def _pf(ps: Sequence[ClosedPosition]) -> Decimal | None:
    gw = sum((p.profit for p in ps if p.profit > 0), ZERO)
    gl = -sum((p.profit for p in ps if p.profit < 0), ZERO)
    return (gw / gl).quantize(Q2) if gl > 0 else None


def _group_insights(
    positions: Sequence[ClosedPosition], key: Callable[[ClosedPosition], str], weak: str, strong: str
) -> list[Insight]:
    groups: dict[str, list[ClosedPosition]] = defaultdict(list)
    for p in positions:
        groups[key(p)].append(p)
    judged = [(k, ps) for k, ps in groups.items() if len(ps) >= MIN_GROUP]
    if len(judged) < 2:
        return []
    out: list[Insight] = []
    judged.sort(key=lambda kv: _expectancy(kv[1]))
    worst_k, worst = judged[0]
    best_k, best = judged[-1]
    if _expectancy(worst) < 0:
        out.append(
            Insight(
                weak,
                "warn",
                {
                    "name": worst_k,
                    "trades": len(worst),
                    "profit": str(sum((p.profit for p in worst), ZERO).quantize(Q2)),
                    "pf": str(_pf(worst)) if _pf(worst) is not None else None,
                },
                len(worst),
            )
        )
    if _expectancy(best) > 0 and best_k != worst_k:
        out.append(
            Insight(
                strong,
                "good",
                {
                    "name": best_k,
                    "trades": len(best),
                    "profit": str(sum((p.profit for p in best), ZERO).quantize(Q2)),
                    "pf": str(_pf(best)) if _pf(best) is not None else None,
                },
                len(best),
            )
        )
    return out


def coach(positions: Sequence[ClosedPosition]) -> dict[str, Any]:
    ps = sorted(positions, key=lambda p: p.close_time)
    n = len(ps)
    insights: list[Insight] = []
    if n < MIN_TOTAL:
        insights.append(Insight("collect_more_data", "info", {"have": n, "need": MIN_TOTAL}, n))
        return {"insights": [i.to_dict() for i in insights], "trades": n, "reliable": False}

    wins = [p for p in ps if p.profit > 0]
    losses = [p for p in ps if p.profit < 0]

    # 1) payoff asymmetry: many small wins wiped out by few big losses
    if wins and losses:
        avg_w = sum((p.profit for p in wins), ZERO) / len(wins)
        avg_l = -sum((p.profit for p in losses), ZERO) / len(losses)
        wr = len(wins) / n * 100
        if avg_l > 2 * avg_w and wr >= 55:
            insights.append(
                Insight(
                    "small_wins_big_losses",
                    "warn",
                    {
                        "avg_win": str(avg_w.quantize(Q2)),
                        "avg_loss": str(avg_l.quantize(Q2)),
                        "win_rate": round(wr, 1),
                    },
                    n,
                )
            )
        elif avg_w >= Decimal("1.5") * avg_l:
            insights.append(
                Insight(
                    "good_payoff",
                    "good",
                    {"payoff": str((avg_w / avg_l).quantize(Q2)) if avg_l > 0 else None},
                    n,
                )
            )

        # 2) holding losers longer than winners (hoping instead of following the plan)
        mw = sum(p.minutes for p in wins) / len(wins)
        ml = sum(p.minutes for p in losses) / len(losses)
        if len(losses) >= MIN_GROUP and len(wins) >= MIN_GROUP and ml > 1.5 * mw and ml - mw > 10:
            insights.append(
                Insight(
                    "holding_losers",
                    "warn",
                    {"loser_min": round(ml, 1), "winner_min": round(mw, 1)},
                    n,
                )
            )

    # 3) best / worst symbol, strategy, hour of day (UTC)
    insights += _group_insights(ps, lambda p: p.symbol, "weak_symbol", "strong_symbol")
    insights += _group_insights(ps, lambda p: p.strategy, "weak_strategy", "strong_strategy")
    insights += _group_insights(ps, lambda p: f"{p.open_time.hour:02d}:00", "weak_hour", "strong_hour")

    # 4) revenge trading: manual trades opened soon after a losing close
    revenge: list[ClosedPosition] = []
    for prev, cur in zip(ps, ps[1:], strict=False):
        if (
            cur.origin == "manual"
            and prev.profit < 0
            and timedelta(0) <= cur.open_time - prev.close_time <= timedelta(minutes=30)
        ):
            revenge.append(cur)
    if len(revenge) >= 3 and sum((p.profit for p in revenge), ZERO) < 0:
        insights.append(
            Insight(
                "revenge_trading",
                "warn",
                {"count": len(revenge), "profit": str(sum((p.profit for p in revenge), ZERO).quantize(Q2))},
                len(revenge),
            )
        )

    # 5) robot vs manual
    robot = [p for p in ps if p.origin == "robot"]
    manual = [p for p in ps if p.origin == "manual"]
    if len(robot) >= MIN_GROUP and len(manual) >= MIN_GROUP:
        er, em = _expectancy(robot), _expectancy(manual)
        insights.append(
            Insight(
                "robot_vs_manual",
                "info" if (er > 0) == (em > 0) else ("good" if er > em else "warn"),
                {"robot": str(er.quantize(Q2)), "manual": str(em.quantize(Q2))},
                len(robot) + len(manual),
            )
        )

    # 6) overtrading: days with many trades tend to be worse
    by_day: dict[str, list[ClosedPosition]] = defaultdict(list)
    for p in ps:
        by_day[p.open_time.date().isoformat()].append(p)
    if len(by_day) >= 5:
        counts = sorted(len(v) for v in by_day.values())
        median = counts[len(counts) // 2]
        busy = [v for v in by_day.values() if len(v) >= max(4, 2 * median)]
        busy_pnl = sum((p.profit for v in busy for p in v), ZERO)
        if len(busy) >= 2 and busy_pnl < 0:
            insights.append(
                Insight(
                    "overtrading_days",
                    "warn",
                    {"days": len(busy), "profit": str(busy_pnl.quantize(Q2)), "median": median},
                    sum(len(v) for v in busy),
                )
            )

    # 7) current streak
    streak = 0
    for p in reversed(ps):
        if p.profit < 0:
            streak += 1
        else:
            break
    if streak >= 3:
        insights.append(Insight("loss_streak_now", "warn", {"count": streak}, streak))

    # 8) exits: how trades end
    reasons: dict[str, int] = defaultdict(int)
    for p in ps:
        reasons[p.close_reason] += 1
    sl_share = reasons.get("sl", 0) / n * 100
    if sl_share >= 70:
        insights.append(Insight("mostly_stopped_out", "warn", {"pct": round(sl_share, 1)}, n))

    if not any(i.level == "warn" for i in insights):
        insights.append(Insight("no_red_flags", "good", {}, n))
    order = {"warn": 0, "good": 1, "info": 2}
    insights.sort(key=lambda i: order[i.level])
    return {"insights": [i.to_dict() for i in insights], "trades": n, "reliable": n >= RELIABLE}
