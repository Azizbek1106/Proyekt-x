from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from app.core.config import Settings, override_settings
from app.domain.types import Candle
from app.market.simulator import MarketSimulator


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    s = Settings(
        _env_file=None,  # type: ignore[call-arg]
        APP_ENV="test",
        DATA_DIR=tmp_path,
        # TEST_DB_DRIVER=sqlite runs the suite in the thread-free mode used by the on-device build
        DATABASE_URL=f"{os.environ.get('TEST_DB_DRIVER', 'sqlite+aiosqlite')}:///{tmp_path / 'test.db'}",
        SECRET_KEY="test-secret-key-that-is-long-enough-123456",
        SYMBOLS="EURUSD,GBPUSD,USDJPY,BTCUSDT",
        WARMUP_SECONDS=0,
        SIM_SPEED=1.0,
        REDIS_URL="",
    )
    override_settings(s)
    yield s
    override_settings(None)


@pytest.fixture(scope="session")
def sim() -> MarketSimulator:
    return MarketSimulator(
        ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "BTCUSDT"], seed=7, history_minutes=20 * 24 * 60
    )


def make_candles(
    closes: list[float], start: datetime | None = None, step_min: int = 15, spread: float = 0.5
) -> list[Candle]:
    start = start or datetime(2026, 1, 5, tzinfo=UTC)
    out = []
    prev = closes[0]
    for i, c in enumerate(closes):
        o = prev
        out.append(
            Candle(
                start + timedelta(minutes=step_min * i), o, max(o, c) + spread, min(o, c) - spread, c, 100.0
            )
        )
        prev = c
    return out


def ohlc(rows: list[tuple[float, float, float, float]], start: datetime | None = None) -> list[Candle]:
    start = start or datetime(2026, 1, 5, tzinfo=UTC)
    return [
        Candle(start + timedelta(minutes=15 * i), o, h, lo, c, 100.0) for i, (o, h, lo, c) in enumerate(rows)
    ]


D = Decimal


@pytest.fixture
async def app_client(settings: Settings) -> AsyncIterator[tuple[object, object]]:
    import httpx

    from app.main import create_app

    app = create_app(settings)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield app, client
