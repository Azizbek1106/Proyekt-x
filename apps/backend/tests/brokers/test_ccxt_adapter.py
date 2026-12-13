"""CcxtSpotBroker against an in-memory fake exchange (no network, no keys)."""

from __future__ import annotations

from decimal import Decimal as D
from typing import Any

import pytest

from app.brokers.ccxt_adapter import CcxtSpotBroker
from app.domain.types import OrderRejected, OrderRequest, Side


class FlakyNetwork(Exception):
    """Stands in for ccxt.NetworkError."""


class FakeExchange:
    def __init__(self, *, ack_only: bool = False) -> None:
        self.ack_only = ack_only  # Bybit-style: market order answered with just an id
        self.bid, self.ask = 100.0, 100.1
        self.orders: list[dict[str, Any]] = []
        self.fail_tickers = 0
        self.closed = False

    async def load_markets(self) -> dict[str, Any]:
        return {
            "BTC/USDT": {
                "base": "BTC",
                "quote": "USDT",
                "precision": {"price": 0.1, "amount": 0.0001},
                "limits": {"amount": {"min": 0.0001, "max": 100}},
                "taker": 0.001,
            }
        }

    async def fetch_ticker(self, symbol: str) -> dict[str, Any]:
        if self.fail_tickers:
            self.fail_tickers -= 1
            raise FlakyNetwork("temporary")
        return {"bid": self.bid, "ask": self.ask, "last": self.bid}

    async def create_order(
        self, symbol: str, type_: str, side: str, amount: float, price: Any, params: dict[str, Any]
    ) -> dict[str, Any]:
        oid = str(len(self.orders) + 1)
        fill = self.ask if side == "buy" else self.bid
        full = {"id": oid, "average": fill, "filled": amount, "fee": {"cost": 0.01}}
        self.orders.append({"symbol": symbol, "side": side, "amount": amount, **params, **full})
        return {"id": oid} if self.ack_only else full

    async def fetch_order(self, oid: str, symbol: str) -> dict[str, Any]:
        o = next(o for o in self.orders if o["id"] == oid)
        return {"id": oid, "average": o["average"], "filled": o["filled"], "fee": o["fee"]}

    async def fetch_order_book(self, symbol: str, limit: int | None = None) -> dict[str, Any]:
        return {
            "bids": [[self.bid, 1.5], [self.bid - 0.1, 2.0]],
            "asks": [[self.ask, 0.7], [self.ask + 0.1, 3.0]],
            "timestamp": 1_700_000_000_000,
        }

    async def fetch_balance(self) -> dict[str, Any]:
        return {"total": {"USDT": 50}}

    async def fetch_time(self) -> int:
        return 0

    async def close(self) -> None:
        self.closed = True


def _broker(ex: FakeExchange) -> CcxtSpotBroker:
    b = CcxtSpotBroker("bybit", "", "", True, ["BTCUSDT", "NOPEUSDT"], exchange=ex)
    b._transient = (FlakyNetwork,)
    return b


def _req(side: Side = Side.BUY, sl: D | None = D("99"), tp: D | None = D("102")) -> OrderRequest:
    return OrderRequest(
        "BTCUSDT",
        side,
        D("0.01"),
        sl,
        tp,
        "cid-1",  # type: ignore[arg-type]
        strategy="trend_pullback",
        origin="robot",
        initial_risk=D("0.011"),
    )


async def test_connect_builds_specs_for_available_symbols_only() -> None:
    b = _broker(FakeExchange())
    await b.connect()
    [spec] = b.symbols()
    assert spec.symbol == "BTCUSDT" and spec.volume_step == D("0.0001") and spec.min_volume == D("0.0001")


@pytest.mark.parametrize("ack_only", [False, True])
async def test_fill_price_is_never_zero(ack_only: bool) -> None:
    ex = FakeExchange(ack_only=ack_only)
    b = _broker(ex)
    await b.connect()
    pos = await b.place_order(_req())
    assert pos.entry_price == D("100.1") and pos.volume == D("0.01")
    ex.bid = 101.0
    deal = await b.close_position(pos.id, reason="manual")
    assert deal.exit_price == D("101.0")
    assert deal.profit == (D("101.0") - D("100.1")) * D("0.01") - D("0.01")


async def test_spot_rejects_shorts_and_missing_stop_loss() -> None:
    b = _broker(FakeExchange())
    await b.connect()
    with pytest.raises(OrderRejected):
        await b.place_order(_req(side=Side.SELL))
    with pytest.raises(OrderRejected):
        await b.place_order(_req(sl=None))


async def test_emulated_stop_loss_closes_position() -> None:
    ex = FakeExchange()
    b = _broker(ex)
    await b.connect()
    pos = await b.place_order(_req())
    ex.bid, ex.ask = 98.9, 99.0  # through the stop
    deals = await b.process_protection()
    assert [d.reason for d in deals] == ["sl"] and not await b.get_open_positions()
    assert [d.reason for d in await b.drain_closed()] == ["sl"]
    assert ex.orders[-1]["side"] == "sell" and ex.orders[-1]["clientOrderId"] != pos.client_order_id


async def test_transient_network_errors_are_retried_for_reads() -> None:
    ex = FakeExchange()
    ex.fail_tickers = 1
    b = _broker(ex)
    tick = await b.get_ticker("BTCUSDT")
    assert tick.bid == D("100.0")


async def test_order_book_maps_levels_and_is_not_simulated() -> None:
    b = _broker(FakeExchange())
    await b.connect()
    book = await b.get_order_book("BTCUSDT", depth=1)
    assert book is not None and book.simulated is False
    assert book.bids == [(D("100.0"), D("1.5"))]
    assert book.asks == [(D("100.1"), D("0.7"))]
    assert int(book.time.timestamp()) == 1_700_000_000
