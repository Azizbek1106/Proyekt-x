"""Timeouts, retries with jittered exponential backoff, and a circuit breaker for broker calls.

Only idempotent READ calls are retried automatically. Order placement is never blindly retried
(a timeout may still have filled) — the reconciler syncs state instead.
"""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


class CircuitOpen(Exception):
    pass


class CircuitBreaker:
    def __init__(self, fail_max: int = 5, reset_timeout: float = 30.0) -> None:
        self.fail_max = fail_max
        self.reset_timeout = reset_timeout
        self.failures = 0
        self.opened_at: float | None = None

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "closed"
        if time.monotonic() - self.opened_at >= self.reset_timeout:
            return "half_open"
        return "open"

    def before(self) -> None:
        if self.state == "open":
            raise CircuitOpen("broker temporarily unavailable")

    def success(self) -> None:
        self.failures, self.opened_at = 0, None

    def failure(self) -> None:
        self.failures += 1
        if self.failures >= self.fail_max:
            self.opened_at = time.monotonic()


async def guarded(
    breaker: CircuitBreaker,
    fn: Callable[[], Awaitable[T]],
    *,
    timeout: float = 10.0,
    retries: int = 0,
    base_delay: float = 0.5,
    transient: tuple[type[BaseException], ...] = (),
) -> T:
    """Call `fn` with a timeout; retry transient network errors with jittered backoff.

    `transient` adds library-specific network errors (e.g. ccxt.NetworkError) to the built-in ones.
    Never pass retries>0 for order placement: a timed-out order may still have been filled.
    """
    attempt = 0
    retryable: tuple[type[BaseException], ...] = (TimeoutError, ConnectionError, OSError, *transient)
    while True:
        breaker.before()
        try:
            result = await asyncio.wait_for(fn(), timeout)
        except retryable as e:
            breaker.failure()
            if attempt >= retries:
                raise
            delay = base_delay * 2**attempt
            await asyncio.sleep(delay + random.uniform(0, delay))
            attempt += 1
            del e
            continue
        breaker.success()
        return result
