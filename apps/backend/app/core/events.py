"""Event bus: Redis Pub/Sub when REDIS_URL is set, in-process fan-out otherwise.

Topics used across the app:
  ticker, candle, account, positions, bot, signal, notification, heartbeat, trade
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any

from app.core.logging import get_logger

log = get_logger(__name__)


class EventBus:
    """In-process pub/sub. Each subscriber gets its own bounded queue."""

    def __init__(self, maxsize: int = 1000) -> None:
        self._subs: set[asyncio.Queue[dict[str, Any]]] = set()
        self._maxsize = maxsize

    async def publish(self, topic: str, data: Any) -> None:
        msg = {"topic": topic, "data": data}
        for q in list(self._subs):
            if q.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()  # drop oldest — slow consumers never block producers
            q.put_nowait(msg)

    @contextlib.asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue[dict[str, Any]]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(self._maxsize)
        self._subs.add(q)
        try:
            yield q
        finally:
            self._subs.discard(q)

    async def close(self) -> None:
        self._subs.clear()


class RedisEventBus(EventBus):
    """Publishes to Redis so several API workers can fan out to their WebSocket clients."""

    CHANNEL = "robot:events"

    def __init__(self, url: str) -> None:
        super().__init__()
        import redis.asyncio as redis  # local import: optional dependency at runtime

        self._redis = redis.from_url(url)
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self._pump())

    async def _pump(self) -> None:
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(self.CHANNEL)
        async for raw in pubsub.listen():
            if raw.get("type") != "message":
                continue
            try:
                msg = json.loads(raw["data"])
            except (ValueError, TypeError):
                continue
            await super().publish(msg["topic"], msg["data"])

    async def publish(self, topic: str, data: Any) -> None:
        try:
            await self._redis.publish(self.CHANNEL, json.dumps({"topic": topic, "data": data}, default=str))
        except Exception:  # Redis down → degrade to local fan-out, never crash the engine
            log.warning("redis publish failed; falling back to local bus")
            await super().publish(topic, data)

    async def close(self) -> None:
        if self._task:
            self._task.cancel()
        await self._redis.aclose()
        await super().close()


async def create_event_bus(redis_url: str) -> EventBus:
    if not redis_url:
        return EventBus()
    bus = RedisEventBus(redis_url)
    try:
        await bus._redis.ping()
    except Exception:
        log.warning("redis unreachable; using in-process event bus")
        return EventBus()
    await bus.start()
    return bus
