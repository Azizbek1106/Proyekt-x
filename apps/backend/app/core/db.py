"""Async SQLAlchemy engine/session and ORM models."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Engine,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    create_engine,
    text,
)
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.types import DateTime, TypeDecorator

MONEY = Numeric(28, 10)


class UTCDateTime(TypeDecorator[datetime]):
    """Always stores/returns timezone-aware UTC datetimes (SQLite drops tzinfo otherwise)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime not allowed — use UTC")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="trader")  # admin | trader | viewer
    language: Mapped[str] = mapped_column(String(4), default="uz")
    totp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(default=False)
    backup_codes: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[int] = mapped_column(BigInteger)
    revoked: Mapped[bool] = mapped_column(default=False)


class Trade(Base):
    __tablename__ = "trades"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    broker: Mapped[str] = mapped_column(String(32))
    mode: Mapped[str] = mapped_column(String(8), default="demo")  # demo | real
    position_id: Mapped[str] = mapped_column(String(64), index=True)
    client_order_id: Mapped[str] = mapped_column(String(64), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(4))
    volume: Mapped[Decimal] = mapped_column(MONEY)
    entry_price: Mapped[Decimal] = mapped_column(MONEY)
    exit_price: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    sl: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    tp: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    initial_risk: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0))
    open_time: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    close_time: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True, index=True)
    profit: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0))
    commission: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0))
    swap: Mapped[Decimal] = mapped_column(MONEY, default=Decimal(0))
    r_multiple: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open | closed
    close_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    strategy: Mapped[str] = mapped_column(String(48), default="manual")
    origin: Mapped[str] = mapped_column(String(8), default="robot")  # robot | manual
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reason: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (Index("ix_trades_symbol_open", "symbol", "open_time"),)


class JournalEntry(Base):
    """Every robot decision (signal, veto, order, modification, close) — structured JSON."""

    __tablename__ = "journal"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    time: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    time: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class Forecast(Base):
    """A user's manual forecast, later scored against what the price actually did."""

    __tablename__ = "forecasts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    timeframe: Mapped[str] = mapped_column(String(8))
    direction: Mapped[str] = mapped_column(String(4))  # buy | sell
    entry: Mapped[Decimal] = mapped_column(MONEY)
    target: Mapped[Decimal] = mapped_column(MONEY)
    stop: Mapped[Decimal] = mapped_column(MONEY)
    horizon_candles: Mapped[int] = mapped_column(Integer, default=24)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    robot_direction: Mapped[str | None] = mapped_column(String(8), nullable=True)
    robot_confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    resolved: Mapped[bool] = mapped_column(default=False)
    outcome: Mapped[str | None] = mapped_column(String(16), nullable=True)  # target | stop | expired
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 0..100
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class KeyValue(Base):
    """Persisted bot settings / feature flags / guardian state."""

    __tablename__ = "kv"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class _SyncSession:
    """`AsyncSession` look-alike over a plain `Session`.

    Used where threads and greenlets are unavailable (the on-device build runs Python in WebAssembly).
    It covers exactly the session API this codebase uses; SQLite calls are fast and local there.
    """

    def __init__(self, session: Session) -> None:
        self._s = session

    async def __aenter__(self) -> _SyncSession:
        return self

    async def __aexit__(self, *exc: object) -> None:
        self._s.close()

    async def execute(self, *args: Any, **kw: Any) -> Any:
        return self._s.execute(*args, **kw)

    async def scalar(self, *args: Any, **kw: Any) -> Any:
        return self._s.scalar(*args, **kw)

    async def scalars(self, *args: Any, **kw: Any) -> Any:
        return self._s.scalars(*args, **kw)

    async def get(self, *args: Any, **kw: Any) -> Any:
        return self._s.get(*args, **kw)

    def add(self, obj: Any) -> None:
        self._s.add(obj)

    def add_all(self, objs: Any) -> None:
        self._s.add_all(objs)

    async def delete(self, obj: Any) -> None:
        self._s.delete(obj)

    async def flush(self, *args: Any) -> None:
        self._s.flush(*args)

    async def refresh(self, *args: Any, **kw: Any) -> None:
        self._s.refresh(*args, **kw)

    async def commit(self) -> None:
        self._s.commit()

    async def rollback(self) -> None:
        self._s.rollback()

    async def close(self) -> None:
        self._s.close()


class _SyncSessionMaker:
    def __init__(self, engine: Engine) -> None:
        self._make = sessionmaker(engine, expire_on_commit=False)

    def __call__(self) -> _SyncSession:
        return _SyncSession(self._make())


class Database:
    """Async engine for `sqlite+aiosqlite://` / `postgresql+asyncpg://` URLs.

    A plain `sqlite:///` URL selects the thread-free mode: a sync engine behind the same async API.
    """

    def __init__(self, url: str) -> None:
        kwargs: dict[str, Any] = {"future": True}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"timeout": 30}
        self.sync_mode = url.startswith("sqlite:")
        self.sync_engine: Engine | None = None
        self.engine: AsyncEngine | None = None
        self.sessionmaker: Any
        if self.sync_mode:
            self.sync_engine = create_engine(url, **kwargs)
            self.sessionmaker = _SyncSessionMaker(self.sync_engine)
        else:
            self.engine = create_async_engine(url, **kwargs)
            self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False)

    async def create_all(self) -> None:
        if self.sync_engine is not None:
            Base.metadata.create_all(self.sync_engine)
            return
        assert self.engine is not None
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def ping(self) -> bool:
        try:
            if self.sync_engine is not None:
                with self.sync_engine.connect() as sconn:
                    sconn.execute(text("SELECT 1"))
                return True
            assert self.engine is not None
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    async def session(self) -> AsyncIterator[AsyncSession]:
        async with self.sessionmaker() as s:
            yield s

    async def dispose(self) -> None:
        if self.sync_engine is not None:
            self.sync_engine.dispose()
        elif self.engine is not None:
            await self.engine.dispose()
