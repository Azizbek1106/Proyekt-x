"""Decision journal + trade ledger + audit log persistence."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.db import AuditLog, JournalEntry, Trade, utcnow
from app.core.logging import get_logger
from app.domain.types import ClosedDeal, Position

log = get_logger(__name__)


class Journal:
    def __init__(self, sessionmaker: async_sessionmaker[Any], broker: str, mode: str) -> None:
        self.sm = sessionmaker
        self.broker = broker
        self.mode = mode

    async def log(
        self, kind: str, payload: dict[str, Any], symbol: str | None = None, time: datetime | None = None
    ) -> None:
        try:
            async with self.sm() as s:
                s.add(JournalEntry(kind=kind, symbol=symbol, payload=payload, time=time or utcnow()))
                await s.commit()
        except Exception:  # journaling must never break trading
            log.exception("journal write failed", extra={"kind": kind})

    async def audit(
        self,
        action: str,
        user_id: int | None = None,
        details: dict[str, Any] | None = None,
        ip: str | None = None,
    ) -> None:
        async with self.sm() as s:
            s.add(AuditLog(action=action, user_id=user_id, details=details, ip=ip))
            await s.commit()

    async def record_open(self, pos: Position, confidence: int | None, reason: dict[str, Any] | None) -> None:
        async with self.sm() as s:
            s.add(
                Trade(
                    broker=self.broker,
                    mode=self.mode,
                    position_id=pos.id,
                    client_order_id=pos.client_order_id,
                    symbol=pos.symbol,
                    side=pos.side.value,
                    volume=pos.volume,
                    entry_price=pos.entry_price,
                    sl=pos.sl,
                    tp=pos.tp,
                    initial_risk=pos.initial_risk,
                    open_time=pos.open_time,
                    commission=pos.commission,
                    status="open",
                    strategy=pos.strategy,
                    origin=pos.origin,
                    confidence=confidence,
                    reason=reason,
                )
            )
            await s.commit()

    async def mark_orphans(self, live_position_ids: set[str]) -> list[dict[str, Any]]:
        """Open journal trades (same broker + mode) the broker no longer reports → status `orphaned`."""
        async with self.sm() as s:
            rows = (
                (
                    await s.execute(
                        select(Trade).where(
                            Trade.status == "open", Trade.broker == self.broker, Trade.mode == self.mode
                        )
                    )
                )
                .scalars()
                .all()
            )
            out: list[dict[str, Any]] = []
            for row in rows:
                if row.position_id in live_position_ids:
                    continue
                row.status, row.close_reason, row.close_time = "orphaned", "restart", utcnow()
                out.append({"id": row.id, "position_id": row.position_id, "symbol": row.symbol})
            await s.commit()
        if out:
            log.warning("orphaned trades", extra={"count": len(out)})
        return out

    async def update_stops(self, position_id: str, sl: Decimal | None, tp: Decimal | None) -> None:
        async with self.sm() as s:
            row = (
                await s.execute(select(Trade).where(Trade.position_id == position_id, Trade.status == "open"))
            ).scalar_one_or_none()
            if row:
                row.sl, row.tp = sl, tp
                await s.commit()

    async def record_close(self, deal: ClosedDeal) -> Trade | None:
        async with self.sm() as s:
            row: Trade | None = (
                await s.execute(
                    select(Trade).where(Trade.position_id == deal.position_id, Trade.status == "open")
                )
            ).scalar_one_or_none()
            r_mult = (deal.profit / deal.initial_risk) if deal.initial_risk > 0 else None
            if row is None:  # unknown (e.g. opened before restart and missed) — still record it
                row = Trade(
                    broker=self.broker,
                    mode=self.mode,
                    position_id=deal.position_id,
                    client_order_id=deal.client_order_id,
                    symbol=deal.symbol,
                    side=deal.side.value,
                    volume=deal.volume,
                    entry_price=deal.entry_price,
                    open_time=deal.open_time,
                    strategy=deal.strategy,
                    origin=deal.origin,
                    initial_risk=deal.initial_risk,
                )
                s.add(row)
            if deal.partial:
                part = Trade(
                    broker=row.broker,
                    mode=row.mode,
                    position_id=row.position_id,
                    client_order_id=row.client_order_id,
                    symbol=row.symbol,
                    side=row.side,
                    volume=deal.volume,
                    entry_price=row.entry_price,
                    exit_price=deal.exit_price,
                    sl=row.sl,
                    tp=row.tp,
                    initial_risk=deal.initial_risk,
                    open_time=row.open_time,
                    close_time=deal.close_time,
                    profit=deal.profit,
                    commission=deal.commission,
                    r_multiple=r_mult,
                    status="closed",
                    close_reason="partial",
                    strategy=row.strategy,
                    origin=row.origin,
                    confidence=row.confidence,
                    reason=row.reason,
                )
                s.add(part)
                row.volume = row.volume - deal.volume
                row.initial_risk = max(Decimal(0), row.initial_risk - deal.initial_risk)
                await s.commit()
                return part
            row.exit_price = deal.exit_price
            row.close_time = deal.close_time
            row.profit = deal.profit
            row.commission = deal.commission
            row.r_multiple = r_mult
            row.status = "closed"
            row.close_reason = deal.reason
            await s.commit()
            return row
