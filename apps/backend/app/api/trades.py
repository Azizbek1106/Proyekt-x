"""Trade history, statistics, CSV export, notes/tags and the decision journal."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import Select, func, or_, select

from app.api.deps import EngineDep, PrincipalDep, SessionDep, TraderDep, api_error
from app.core.db import JournalEntry, Trade
from app.services import stats as st
from app.services.coach import coach

router = APIRouter(tags=["trades"])


def trade_dict(t: Trade) -> dict[str, Any]:
    def s(v: Decimal | None) -> str | None:
        return str(v) if v is not None else None

    return {
        "id": t.id,
        "position_id": t.position_id,
        "broker": t.broker,
        "mode": t.mode,
        "symbol": t.symbol,
        "side": t.side,
        "volume": s(t.volume),
        "entry_price": s(t.entry_price),
        "exit_price": s(t.exit_price),
        "sl": s(t.sl),
        "tp": s(t.tp),
        "open_time": int(t.open_time.timestamp()),
        "close_time": int(t.close_time.timestamp()) if t.close_time else None,
        "profit": s(t.profit.quantize(Decimal("0.01"))),
        "commission": s(t.commission.quantize(Decimal("0.01"))),
        "r_multiple": s(t.r_multiple.quantize(Decimal("0.01"))) if t.r_multiple is not None else None,
        "status": t.status,
        "close_reason": t.close_reason,
        "strategy": t.strategy,
        "origin": t.origin,
        "confidence": t.confidence,
        "reason": t.reason,
        "notes": t.notes,
        "tags": t.tags or [],
        "duration_min": round((t.close_time - t.open_time).total_seconds() / 60, 1) if t.close_time else None,
    }


def _ts(v: int | None) -> datetime | None:
    return datetime.fromtimestamp(v, UTC) if v else None


def _filtered(
    q: Select[Any],
    symbol: str | None,
    status: str | None,
    strategy: str | None,
    origin: str | None,
    date_from: int | None,
    date_to: int | None,
    search: str | None,
    result: str | None,
) -> Select[Any]:
    if symbol:
        q = q.where(Trade.symbol == symbol)
    if status:
        q = q.where(Trade.status == status)
    if strategy:
        q = q.where(Trade.strategy == strategy)
    if origin:
        q = q.where(Trade.origin == origin)
    if date_from:
        q = q.where(Trade.open_time >= _ts(date_from))
    if date_to:
        q = q.where(Trade.open_time <= _ts(date_to))
    if search:
        like = f"%{search[:100]}%"
        q = q.where(or_(Trade.notes.ilike(like), Trade.symbol.ilike(like), Trade.strategy.ilike(like)))
    if result == "win":
        q = q.where(Trade.profit > 0)
    elif result == "loss":
        q = q.where(Trade.profit < 0)
    return q


@router.get("/trades")
async def list_trades(
    p: PrincipalDep,
    session: SessionDep,
    symbol: str | None = None,
    status: Literal["open", "closed", "orphaned"] | None = None,
    strategy: str | None = None,
    origin: str | None = None,
    tag: str | None = None,
    date_from: int | None = None,
    date_to: int | None = None,
    search: str | None = None,
    result: Literal["win", "loss"] | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> dict[str, Any]:
    q = _filtered(select(Trade), symbol, status, strategy, origin, date_from, date_to, search, result)
    rows = (await session.execute(q.order_by(Trade.open_time.desc(), Trade.id.desc()))).scalars().all()
    if tag:
        rows = [r for r in rows if r.tags and tag in r.tags]
    total = len(rows)
    items = rows[(page - 1) * page_size : page * page_size]
    return {"items": [trade_dict(t) for t in items], "total": total, "page": page, "page_size": page_size}


@router.get("/trades/stats")
async def trade_stats(
    p: PrincipalDep,
    session: SessionDep,
    engine: EngineDep,
    date_from: int | None = None,
    date_to: int | None = None,
) -> dict[str, Any]:
    q = _filtered(select(Trade), None, None, None, None, date_from, date_to, None, None)
    rows = (await session.execute(q)).scalars().all()
    positions = st.aggregate(rows)
    start = (
        engine.s.PAPER_START_BALANCE
        if engine.broker.name == "paper"
        else (
            engine.account.balance - sum((x.profit for x in positions), Decimal(0))
            if engine.account
            else Decimal(1000)
        )
    )
    return {
        "summary": st.summary(positions, start),
        "by_symbol": st.breakdown(positions, "symbol"),
        "by_strategy": st.breakdown(positions, "strategy"),
        "by_tag": st.breakdown(positions, "tag"),
        "by_origin": st.breakdown(positions, "origin"),
        "calendar": st.calendar(positions),
        "disclaimer": "Past performance does not guarantee future results.",
    }


@router.get("/coach")
async def ai_coach(
    p: PrincipalDep, session: SessionDep, days: int = Query(90, ge=1, le=3650)
) -> dict[str, Any]:
    """Explainable, rule-based feedback on the user's own history (no predictions, no promises)."""
    since = datetime.now(UTC).timestamp() - days * 86400
    rows = (await session.execute(select(Trade).where(Trade.open_time >= _ts(int(since))))).scalars().all()
    return coach(st.aggregate(rows))


@router.get("/trades/export.csv")
async def export_csv(p: PrincipalDep, session: SessionDep, sep: Literal[",", ";"] = ",") -> StreamingResponse:
    rows = (await session.execute(select(Trade).order_by(Trade.open_time))).scalars().all()
    buf = io.StringIO()
    cols = [
        "id",
        "position_id",
        "mode",
        "symbol",
        "side",
        "volume",
        "entry_price",
        "exit_price",
        "sl",
        "tp",
        "open_time",
        "close_time",
        "profit",
        "commission",
        "r_multiple",
        "status",
        "close_reason",
        "strategy",
        "origin",
        "confidence",
        "notes",
        "tags",
    ]
    w = csv.writer(buf, delimiter=sep)
    w.writerow(cols)
    for t in rows:
        d = trade_dict(t)
        d["open_time"] = t.open_time.isoformat()
        d["close_time"] = t.close_time.isoformat() if t.close_time else ""
        d["tags"] = "|".join(d["tags"])
        w.writerow(["" if d.get(c) is None else _safe_cell(d.get(c)) for c in cols])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=trades.csv"},
    )


def _safe_cell(v: Any) -> Any:
    """Prevent CSV/formula injection when the file is opened in Excel."""
    if (
        isinstance(v, str)
        and v[:1] in ("=", "+", "-", "@")
        and not v.replace(".", "", 1).lstrip("-").isdigit()
    ):
        return "'" + v
    return v


class TradePatch(BaseModel):
    notes: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = Field(default=None, max_length=20)


@router.patch("/trades/{trade_id}")
async def patch_trade(trade_id: int, body: TradePatch, p: TraderDep, session: SessionDep) -> dict[str, Any]:
    t = await session.get(Trade, trade_id)
    if t is None:
        raise api_error("not_found", 404)
    if body.notes is not None:
        t.notes = body.notes
    if body.tags is not None:
        t.tags = sorted({x.strip()[:32] for x in body.tags if x.strip()})
    await session.commit()
    return trade_dict(t)


@router.get("/journal")
async def journal(
    p: PrincipalDep,
    session: SessionDep,
    kind: str | None = None,
    symbol: str | None = None,
    limit: int = Query(100, le=500),
) -> list[dict[str, Any]]:
    q = select(JournalEntry)
    if kind:
        q = q.where(JournalEntry.kind == kind)
    if symbol:
        q = q.where(JournalEntry.symbol == symbol)
    rows = (await session.execute(q.order_by(JournalEntry.id.desc()).limit(limit))).scalars().all()
    return [
        {
            "id": r.id,
            "time": int(r.time.timestamp()),
            "kind": r.kind,
            "symbol": r.symbol,
            "payload": r.payload,
        }
        for r in rows
    ]


@router.get("/journal/counts")
async def journal_counts(p: PrincipalDep, session: SessionDep) -> dict[str, int]:
    rows = (await session.execute(select(JournalEntry.kind, func.count()).group_by(JournalEntry.kind))).all()
    return {k: int(c) for k, c in rows}
