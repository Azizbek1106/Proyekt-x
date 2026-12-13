"""Shared API dependencies: DB session, current user, roles, step-up 2FA, rate limiting."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.db import Database, User
from app.core.security import TokenError, decode_token
from app.execution.engine import TradingEngine

bearer = HTTPBearer(auto_error=False)


def get_settings_dep(request: Request) -> Settings:
    s: Settings = request.app.state.settings
    return s


def get_engine(request: Request) -> TradingEngine:
    e: TradingEngine = request.app.state.engine
    return e


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    db: Database = request.app.state.db
    async with db.sessionmaker() as s:
        yield s


SessionDep = Annotated[AsyncSession, Depends(get_session)]
EngineDep = Annotated[TradingEngine, Depends(get_engine)]
SettingsDep = Annotated[Settings, Depends(get_settings_dep)]


@dataclass(slots=True)
class Principal:
    user: User
    claims: dict[str, Any]

    @property
    def id(self) -> int:
        return self.user.id

    @property
    def role(self) -> str:
        return self.user.role


def api_error(code: str, http: int = 400, **params: Any) -> HTTPException:
    return HTTPException(status_code=http, detail={"code": code, "params": params})


async def current_principal(
    session: SessionDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Principal:
    if creds is None:
        raise api_error("not_authenticated", status.HTTP_401_UNAUTHORIZED)
    try:
        claims = decode_token(creds.credentials, "access")
    except TokenError as e:
        raise api_error("invalid_token", status.HTTP_401_UNAUTHORIZED) from e
    user = await session.get(User, int(claims["sub"]))
    if user is None:
        raise api_error("invalid_token", status.HTTP_401_UNAUTHORIZED)
    return Principal(user, claims)


PrincipalDep = Annotated[Principal, Depends(current_principal)]


def require_role(*roles: str):  # type: ignore[no-untyped-def]
    async def dep(p: PrincipalDep) -> Principal:
        if p.role not in roles:
            raise api_error("forbidden", status.HTTP_403_FORBIDDEN, need=",".join(roles))
        return p

    return dep


TraderDep = Annotated[Principal, Depends(require_role("admin", "trader"))]
AdminDep = Annotated[Principal, Depends(require_role("admin"))]


def require_recent_mfa_if_real(p: Principal, settings: Settings) -> None:
    """Real money: 2FA must be enabled and verified within the last REAL_MODE_2FA_WINDOW_MIN minutes."""
    if settings.DEMO_MODE:
        return
    if not p.user.totp_enabled:
        raise api_error("2fa_required_for_real", status.HTTP_403_FORBIDDEN)
    mfa_at = int(p.claims.get("mfa_at") or 0)
    if time.time() - mfa_at > settings.REAL_MODE_2FA_WINDOW_MIN * 60:
        raise api_error("2fa_step_up_required", status.HTTP_403_FORBIDDEN)


class RateLimiter:
    """In-memory sliding window. Good enough for a single self-hosted instance."""

    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window: float) -> None:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            raise api_error(
                "rate_limited", status.HTTP_429_TOO_MANY_REQUESTS, retry_after=int(window - (now - q[0])) + 1
            )
        q.append(now)


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit(limit: int, window: float, scope: str):  # type: ignore[no-untyped-def]
    async def dep(request: Request) -> None:
        limiter.check(f"{scope}:{client_ip(request)}", limit, window)

    return Depends(dep)
