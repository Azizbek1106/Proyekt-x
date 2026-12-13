"""Tiny key/value persistence for bot settings, guardian state and feature flags."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.db import KeyValue


async def kv_get(sm: async_sessionmaker[Any], key: str, default: Any = None) -> Any:
    async with sm() as s:
        row = await s.get(KeyValue, key)
        return row.value if row else default


async def kv_set(sm: async_sessionmaker[Any], key: str, value: Any) -> None:
    async with sm() as s:
        row = await s.get(KeyValue, key)
        if row:
            row.value = value
        else:
            s.add(KeyValue(key=key, value=value))
        await s.commit()
