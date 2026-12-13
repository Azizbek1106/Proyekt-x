"""Score users' manual forecasts against what the price actually did ("You vs Robot")."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import select

from app.core.db import Forecast, utcnow
from app.domain.types import Candle, tf_seconds

if TYPE_CHECKING:
    from app.execution.engine import TradingEngine


def evaluate_path(
    direction: str, entry: float, target: float, stop: float, candles: Sequence[Candle], horizon: int
) -> tuple[str, int] | None:
    """Returns (outcome, score 0..100) or None if still running. Stop is assumed first when both hit
    in the same candle (conservative)."""
    path = list(candles)[:horizon]
    for c in path:
        if direction == "buy":
            if c.low <= stop:
                return "stop", 0
            if c.high >= target:
                return "target", 100
        else:
            if c.high >= stop:
                return "stop", 0
            if c.low <= target:
                return "target", 100
    if len(path) < horizon:
        return None
    last = path[-1].close
    dist = target - entry
    progress = (last - entry) / dist if dist else 0.0
    return "expired", int(max(0, min(99, round(progress * 100))))


async def resolve_due(engine: TradingEngine) -> int:
    resolved = 0
    async with engine.db.sessionmaker() as s:
        rows = (await s.execute(select(Forecast).where(Forecast.resolved.is_(False)))).scalars().all()
        for f in rows:
            try:
                candles = await engine.broker.get_candles(
                    f.symbol, f.timeframe, min(f.horizon_candles + 50, 1000)
                )
            except Exception:
                continue
            created = f.created_at.timestamp()
            after = [c for c in candles if c.time.timestamp() >= created - tf_seconds(f.timeframe) + 1]
            res = evaluate_path(
                f.direction, float(f.entry), float(f.target), float(f.stop), after, f.horizon_candles
            )
            if res is None:
                continue
            f.outcome, f.score = res
            f.resolved = True
            f.resolved_at = utcnow()
            resolved += 1
        if resolved:
            await s.commit()
    return resolved


def forecast_stats(rows: Sequence[Forecast]) -> dict[str, Any]:
    done = [f for f in rows if f.resolved]
    hits = [f for f in done if f.outcome == "target"]
    robot_known = [f for f in done if f.robot_direction in ("buy", "sell")]
    robot_right = [
        f
        for f in robot_known
        if (f.robot_direction == f.direction and f.outcome == "target")
        or (f.robot_direction != f.direction and f.outcome == "stop")
    ]
    return {
        "total": len(rows),
        "resolved": len(done),
        "hit_rate": round(len(hits) / len(done) * 100, 1) if done else None,
        "avg_score": round(sum(f.score or 0 for f in done) / len(done), 1) if done else None,
        "robot_agreement": round(
            sum(1 for f in robot_known if f.robot_direction == f.direction) / len(robot_known) * 100, 1
        )
        if robot_known
        else None,
        "robot_hit_rate": round(len(robot_right) / len(robot_known) * 100, 1) if robot_known else None,
    }


def forecast_dict(f: Forecast) -> dict[str, Any]:
    def s(v: Decimal | None) -> str | None:
        return str(v) if v is not None else None

    def t(v: datetime | None) -> int | None:
        return int(v.timestamp()) if v else None

    return {
        "id": f.id,
        "symbol": f.symbol,
        "timeframe": f.timeframe,
        "direction": f.direction,
        "entry": s(f.entry),
        "target": s(f.target),
        "stop": s(f.stop),
        "horizon_candles": f.horizon_candles,
        "note": f.note,
        "robot_direction": f.robot_direction,
        "robot_confidence": f.robot_confidence,
        "created_at": t(f.created_at),
        "resolved": f.resolved,
        "outcome": f.outcome,
        "score": f.score,
        "resolved_at": t(f.resolved_at),
    }
