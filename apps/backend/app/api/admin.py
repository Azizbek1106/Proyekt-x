"""Admin: users/roles, audit log, error journal."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.api.auth import user_dict
from app.api.deps import AdminDep, SessionDep, api_error
from app.core.db import AuditLog, JournalEntry, User

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users")
async def users(p: AdminDep, session: SessionDep) -> list[dict[str, Any]]:
    rows = (await session.execute(select(User).order_by(User.id))).scalars().all()
    return [user_dict(u) for u in rows]


class RoleIn(BaseModel):
    role: Literal["admin", "trader", "viewer"]


@router.patch("/users/{user_id}")
async def set_role(user_id: int, body: RoleIn, p: AdminDep, session: SessionDep) -> dict[str, Any]:
    u = await session.get(User, user_id)
    if u is None:
        raise api_error("not_found", 404)
    if u.id == p.id and body.role != "admin":
        raise api_error("cannot_demote_self")
    u.role = body.role
    session.add(AuditLog(action="role_changed", user_id=p.id, details={"target": user_id, "role": body.role}))
    await session.commit()
    return user_dict(u)


@router.get("/audit")
async def audit(p: AdminDep, session: SessionDep, limit: int = Query(200, le=1000)) -> list[dict[str, Any]]:
    rows = (await session.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))).scalars().all()
    return [
        {
            "id": r.id,
            "time": int(r.time.timestamp()),
            "user_id": r.user_id,
            "action": r.action,
            "ip": r.ip,
            "details": r.details,
        }
        for r in rows
    ]


@router.get("/errors")
async def errors(p: AdminDep, session: SessionDep, limit: int = Query(200, le=1000)) -> list[dict[str, Any]]:
    kinds = ("order_rejected", "manage_rejected")
    rows = (
        (
            await session.execute(
                select(JournalEntry)
                .where(JournalEntry.kind.in_(kinds))
                .order_by(JournalEntry.id.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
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
