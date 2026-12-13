"""Trade statistics. Positions are aggregated from (possibly partial) trade rows by position_id."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.core.db import Trade
from app.risk.kelly import kelly
from app.risk.of_ruin import risk_of_ruin

ZERO = Decimal(0)
Q2 = Decimal("0.01")


@dataclass(slots=True)
class ClosedPosition:
    position_id: str
    symbol: str
    side: str
    strategy: str
    origin: str
    open_time: datetime
    close_time: datetime
    profit: Decimal
    initial_risk: Decimal
    tags: list[str]
    close_reason: str

    @property
    def r(self) -> Decimal | None:
        return self.profit / self.initial_risk if self.initial_risk > 0 else None

    @property
    def minutes(self) -> float:
        return (self.close_time - self.open_time).total_seconds() / 60


def aggregate(rows: Sequence[Trade]) -> list[ClosedPosition]:
    groups: dict[str, list[Trade]] = defaultdict(list)
    for r in rows:
        if r.status == "closed" and r.close_time is not None:
            groups[r.position_id].append(r)
    out: list[ClosedPosition] = []
    for pid, parts in groups.items():
        final = max(parts, key=lambda x: x.close_time or x.open_time)
        if all(p.close_reason == "partial" for p in parts):  # still open — count once fully closed
            continue
        out.append(
            ClosedPosition(
                pid,
                final.symbol,
                final.side,
                final.strategy,
                final.origin,
                final.open_time,
                final.close_time or final.open_time,
                sum((p.profit for p in parts), ZERO),
                sum((p.initial_risk for p in parts), ZERO),
                final.tags or [],
                final.close_reason or "",
            )
        )
    out.sort(key=lambda x: x.close_time)
    return out


def _streaks(profits: list[Decimal]) -> tuple[int, int]:
    best_w = best_l = cur_w = cur_l = 0
    for p in profits:
        if p > 0:
            cur_w, cur_l = cur_w + 1, 0
        elif p < 0:
            cur_l, cur_w = cur_l + 1, 0
        best_w, best_l = max(best_w, cur_w), max(best_l, cur_l)
    return best_w, best_l


def summary(positions: Sequence[ClosedPosition], start_equity: Decimal) -> dict[str, Any]:
    n = len(positions)
    profits = [p.profit for p in positions]
    wins = [x for x in profits if x > 0]
    losses = [x for x in profits if x < 0]
    gross_win = sum(wins, ZERO)
    gross_loss = -sum(losses, ZERO)
    total = sum(profits, ZERO)
    equity = start_equity
    peak = start_equity
    max_dd = ZERO
    max_dd_pct = ZERO
    curve = []
    for p in positions:
        equity += p.profit
        peak = max(peak, equity)
        dd = peak - equity
        if dd > max_dd:
            max_dd = dd
            max_dd_pct = dd / peak * 100 if peak > 0 else ZERO
        curve.append({"time": int(p.close_time.timestamp()), "equity": float(equity)})
    rs = [p.r for p in positions if p.r is not None]
    r_floats = [float(r) for r in rs]
    sharpe = None
    if len(r_floats) >= 5:
        mean = sum(r_floats) / len(r_floats)
        sd = math.sqrt(sum((x - mean) ** 2 for x in r_floats) / (len(r_floats) - 1)) or None
        sharpe = round(mean / sd * math.sqrt(len(r_floats)), 2) if sd else None
    best_w, best_l = _streaks(profits)
    k = kelly(rs) if rs else None
    ruin = risk_of_ruin(r_floats, 1.0) if len(r_floats) >= 10 else None
    best = max(positions, key=lambda p: p.profit, default=None)
    worst = min(positions, key=lambda p: p.profit, default=None)
    return {
        "trades": n,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(len(wins) / n * 100, 1) if n else None,
        "total_profit": str(total.quantize(Q2)),
        "return_pct": str((total / start_equity * 100).quantize(Q2)) if start_equity > 0 else None,
        "profit_factor": str((gross_win / gross_loss).quantize(Q2)) if gross_loss > 0 else None,
        "avg_win": str((gross_win / len(wins)).quantize(Q2)) if wins else None,
        "avg_loss": str((-gross_loss / len(losses)).quantize(Q2)) if losses else None,
        "expectancy_r": round(sum(r_floats) / len(r_floats), 3) if r_floats else None,
        "max_drawdown": str(max_dd.quantize(Q2)),
        "max_drawdown_pct": str(max_dd_pct.quantize(Q2)),
        "sharpe": sharpe,
        "best_trade": {"symbol": best.symbol, "profit": str(best.profit.quantize(Q2))} if best else None,
        "worst_trade": {"symbol": worst.symbol, "profit": str(worst.profit.quantize(Q2))} if worst else None,
        "avg_duration_min": round(sum(p.minutes for p in positions) / n, 1) if n else None,
        "max_win_streak": best_w,
        "max_loss_streak": best_l,
        "equity_curve": [
            {
                "time": int(positions[0].open_time.timestamp()) if positions else 0,
                "equity": float(start_equity),
            }
        ]
        + curve,
        "kelly": {
            "full": str(k.full_kelly.quantize(Decimal("0.001"))),
            "quarter_capped": str(k.fraction.quantize(Decimal("0.001"))),
            "reliable": k.reliable,
        }
        if k
        else None,
        "risk_of_ruin": ruin.to_dict() if ruin else None,
        "r_histogram": _histogram(r_floats),
    }


def _histogram(rs: list[float]) -> list[dict[str, Any]]:
    if not rs:
        return []
    edges = [-3, -2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2, 3, 5]
    counts = [0] * (len(edges) + 1)
    for r in rs:
        i = sum(1 for e in edges if r >= e)
        counts[i] += 1
    labels = ["<-3"] + [f"{edges[i]}..{edges[i + 1]}" for i in range(len(edges) - 1)] + [f">{edges[-1]}"]
    return [{"bucket": lab, "count": c} for lab, c in zip(labels, counts, strict=True)]


def breakdown(positions: Sequence[ClosedPosition], key: str) -> list[dict[str, Any]]:
    groups: dict[str, list[ClosedPosition]] = defaultdict(list)
    for p in positions:
        if key == "tag":
            for t in p.tags or ["—"]:
                groups[t].append(p)
        else:
            groups[str(getattr(p, key))].append(p)
    out = []
    for k, ps in groups.items():
        profits = [p.profit for p in ps]
        w = sum(1 for x in profits if x > 0)
        gl = -sum((x for x in profits if x < 0), ZERO)
        gw = sum((x for x in profits if x > 0), ZERO)
        out.append(
            {
                "key": k,
                "trades": len(ps),
                "win_rate": round(w / len(ps) * 100, 1),
                "profit": str(sum(profits, ZERO).quantize(Q2)),
                "profit_factor": str((gw / gl).quantize(Q2)) if gl > 0 else None,
            }
        )
    return sorted(out, key=lambda x: Decimal(x["profit"]), reverse=True)


def calendar(positions: Sequence[ClosedPosition]) -> list[dict[str, Any]]:
    days: dict[str, list[ClosedPosition]] = defaultdict(list)
    for p in positions:
        days[p.close_time.strftime("%Y-%m-%d")].append(p)
    return [
        {"date": d, "profit": str(sum((p.profit for p in ps), ZERO).quantize(Q2)), "trades": len(ps)}
        for d, ps in sorted(days.items())
    ]
