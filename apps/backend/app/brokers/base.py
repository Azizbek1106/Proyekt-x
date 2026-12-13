"""BrokerAdapter: the only way the app talks to a broker (Strategy pattern)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal

from app.domain.types import (
    AccountInfo,
    Candle,
    ClosedDeal,
    OrderBook,
    OrderRequest,
    Position,
    SymbolSpec,
    Tick,
)


class BrokerAdapter(ABC):
    name: str = "base"
    is_demo: bool = True
    supports_short: bool = True
    native_protection: bool = True  # broker holds SL/TP itself (else the engine emulates them)

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def disconnect(self) -> None: ...

    @abstractmethod
    async def account_info(self) -> AccountInfo: ...

    async def get_balance(self) -> Decimal:
        return (await self.account_info()).balance

    @abstractmethod
    def symbols(self) -> list[SymbolSpec]: ...

    def spec(self, symbol: str) -> SymbolSpec:
        for s in self.symbols():
            if s.symbol == symbol:
                return s
        raise KeyError(symbol)

    @abstractmethod
    async def get_candles(
        self, symbol: str, timeframe: str, limit: int = 500, include_current: bool = False
    ) -> list[Candle]: ...

    @abstractmethod
    async def get_ticker(self, symbol: str) -> Tick: ...

    async def get_order_book(self, symbol: str, depth: int = 15) -> OrderBook | None:
        """Market depth, or None when the broker does not publish it."""
        return None

    @abstractmethod
    async def place_order(self, req: OrderRequest) -> Position:
        """Market order with SL (mandatory) and optional TP. Raises OrderRejected."""

    @abstractmethod
    async def modify_order(self, position_id: str, sl: Decimal | None, tp: Decimal | None) -> Position: ...

    @abstractmethod
    async def close_position(
        self, position_id: str, volume: Decimal | None = None, reason: str = "manual"
    ) -> ClosedDeal: ...

    @abstractmethod
    async def get_open_positions(self) -> list[Position]: ...

    @abstractmethod
    async def get_history(self, since: datetime | None = None) -> list[ClosedDeal]: ...

    async def drain_closed(self) -> list[ClosedDeal]:
        """Deals closed by the broker itself (SL/TP) since the last call."""
        return []

    async def ping(self) -> float | None:
        """Round-trip latency in ms, None if unreachable."""
        return 0.0

    def now(self) -> datetime:
        from datetime import UTC

        return datetime.now(UTC)
