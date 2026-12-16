"""Binance spot broker over the WebSocket API against an in-process fake exchange (no network).

Covers signing (the documented test vector), buy → exchange-held OCO protection, the no-stop-left
guarantee, stops hit on the exchange, manual close, stop moves and recovery after a restart.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from app.brokers.binance_spot import BinanceSpotBroker, sign
from app.domain.types import Candle, OrderRejected, OrderRequest, Side
from app.market.live import LiveMarket
from tests.brokers.fake_binance_ws import KEY, SECRET, FakeBinanceWs


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def live_market(clock: Clock, price: str = "100000") -> LiveMarket:
    m = LiveMarket(["BTCUSDT"], clock=clock, timeframes={"1m": 60})
    set_price(m, price)
    return m


def set_price(m: LiveMarket, price: str) -> None:
    p = D(price)
    t = datetime.fromtimestamp(int(time.time()) // 60 * 60, UTC)
    m.on_kline("BTCUSDT", Candle(t, float(p), float(p), float(p), float(p), 1.0), closed=False)
    m.on_depth("BTCUSDT", [(p - D("0.01"), D(1))], [(p, D(1))])


async def broker(ex: FakeBinanceWs, clock: Clock | None = None) -> BinanceSpotBroker:
    b = BinanceSpotBroker(
        KEY,
        SECRET,
        testnet=True,
        symbols=["BTCUSDT", "NOPEUSDT"],
        market=live_market(clock or Clock()),
        connect=ex.connect,
        api_url="wss://fake/ws-api/v3",
        poll_sec=0,
    )
    await b.connect()
    return b


def buy(
    coid: str = "r-0123456789abcdef0123", vol: str = "0.001", sl: str = "99000", tp: str | None = "102000"
) -> OrderRequest:
    return OrderRequest("BTCUSDT", Side.BUY, D(vol), D(sl), D(tp) if tp else None, coid, initial_risk=D("1"))


def test_signature_matches_the_documented_example() -> None:
    # the public example from binance-spot-api-docs (web-socket-api.md), not a real key
    params = {
        "apiKey": "vmPUZE6mv9SD5VNHk4HlWFsOr6aKE2zvsw0MuIgwCIPy6utIco14y7Ju91duEh8A",  # gitleaks:allow
        "price": "52000.00",
        "quantity": "0.01000000",
        "recvWindow": "100",
        "side": "SELL",
        "symbol": "BTCUSDT",
        "timeInForce": "GTC",
        "timestamp": "1645423376532",
        "type": "LIMIT",
    }
    secret = "NhqPtmdSJYdKjVHjA7PZj4Mge3R5YNiP1e3UZjInClVN65XAbvqqM6A7H5fATj0j"  # gitleaks:allow
    assert sign(params, secret) == "aa1b5712c094bc4e57c05a1a5c1fd8d88dcd628338ea863fec7b88e59fe2db24"


async def test_connect_reads_filters_syncs_clock_and_hides_the_key() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    spec = b.spec("BTCUSDT")
    assert [s.symbol for s in b.symbols()] == ["BTCUSDT"]  # the unknown symbol is skipped
    assert (spec.tick_size, spec.volume_step, spec.min_volume) == (D("0.01"), D("0.00001"), D("0.00001"))
    assert 1000 <= b.client.offset_ms <= 2000  # the fake exchange clock is 1.5 s ahead
    assert KEY not in repr(b.client) and SECRET not in repr(b.client)
    assert b.is_demo and b.name == "binance-testnet" and not b.supports_short
    await b.disconnect()


async def test_key_without_trading_permission_is_refused() -> None:
    with pytest.raises(RuntimeError, match="cannot trade"):
        await broker(FakeBinanceWs(can_trade=False))


async def test_buy_is_protected_on_the_exchange_at_once() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy())
    # 0.001 BTC bought, 0.1% fee taken in BTC → 0.000999 held; the lot step (0.00001) leaves
    # 0.00099 to sell and protect (the 0.000009 rest is dust below the minimum quantity)
    assert pos.volume == D("0.00099") and pos.entry_price == D("100000")
    assert pos.commission == D("0.1")
    legs = {o["clientOrderId"]: o for o in ex.open_orders()}
    assert set(legs) == {f"{pos.id}-s1", f"{pos.id}-t1"}
    assert legs[f"{pos.id}-s1"]["type"] == "STOP_LOSS" and D(legs[f"{pos.id}-s1"]["stopPrice"]) == D(99000)
    assert legs[f"{pos.id}-t1"]["type"] == "LIMIT_MAKER" and D(legs[f"{pos.id}-t1"]["price"]) == D(102000)
    assert ex.balances["BTC"] == D("0.000009") and ex.locked["BTC"] == D("0.00099")
    acct = await b.account_info()
    assert acct.currency == "USDT" and acct.is_demo
    await b.disconnect()


async def test_without_tp_a_single_stop_order_is_used() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy(tp=None))
    assert [o["clientOrderId"] for o in ex.open_orders()] == [f"{pos.id}-s1"]
    await b.disconnect()


async def test_if_protection_fails_the_coins_are_sold_at_once() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    ex.fail_oco = 2  # both attempts are rejected
    with pytest.raises(OrderRejected) as e:
        await b.place_order(buy())
    assert e.value.code == "protection_failed"
    assert not b.positions and not ex.open_orders()
    assert ex.balances["BTC"] < D("0.00001")  # only dust is left, nothing without a stop
    assert ex.orders["r-0123456789abcdef0123-f"]["status"] == "FILLED"
    await b.disconnect()


@pytest.mark.parametrize(
    ("req", "code"),
    [
        (OrderRequest("BTCUSDT", Side.SELL, D("0.001"), D("101000"), None, "r-1"), "short_not_supported"),
        (buy(vol="0.00004"), "below_min_notional"),  # $4 < $5 minimum
        (buy(sl="100500"), "invalid_stops"),  # stop above the price
        (buy(tp="99500"), "invalid_stops"),  # target below the price
    ],
)
async def test_rejections_before_anything_is_sent(req: OrderRequest, code: str) -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    with pytest.raises(OrderRejected) as e:
        await b.place_order(req)
    assert e.value.code == code
    assert "order.place" not in ex.calls
    await b.disconnect()


async def test_no_order_on_a_stale_price() -> None:
    ex = FakeBinanceWs()
    clock = Clock()
    b = await broker(ex, clock)
    clock.t += 60
    with pytest.raises(OrderRejected) as e:
        await b.place_order(buy())
    assert e.value.code == "stale_price"
    await b.disconnect()


async def test_stop_hit_on_the_exchange_becomes_a_closed_deal() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy())
    assert await b.drain_closed() == []  # still open
    ex.hit_stop()
    deals = await b.drain_closed()
    assert len(deals) == 1
    d = deals[0]
    assert d.reason == "sl" and d.exit_price == D(99000) and d.volume == pos.volume
    assert d.profit < 0
    assert not b.positions and not ex.open_orders()
    await b.disconnect()


async def test_close_cancels_the_protection_and_sells() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy())
    ex.price["BTCUSDT"] = D(101000)
    deal = await b.close_position(pos.id)
    assert deal.reason == "manual" and deal.exit_price == D(101000) and not deal.partial
    assert deal.profit > 0
    assert not ex.open_orders() and ex.balances["BTC"] < D("0.00001") and ex.locked["BTC"] == 0
    assert not b.positions
    await b.disconnect()


async def test_partial_close_protects_the_rest() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy(vol="0.002"))
    deal = await b.close_position(pos.id, D("0.001"))
    assert deal.partial and deal.volume == D("0.001")
    rest = b.positions[pos.id]
    assert rest.volume == D("0.00099")  # 0.00199 held − 0.001 sold
    assert {o["clientOrderId"] for o in ex.open_orders()} == {f"{pos.id}-s2", f"{pos.id}-t2"}
    await b.disconnect()


async def test_moving_the_stop_replaces_the_exchange_orders() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy())
    moved = await b.modify_order(pos.id, D("100000"), None)
    assert moved.sl == D("100000")
    legs = {o["clientOrderId"]: o for o in ex.open_orders()}
    assert set(legs) == {f"{pos.id}-s2", f"{pos.id}-t2"}
    assert D(legs[f"{pos.id}-s2"]["stopPrice"]) == D("100000")
    ex.hit_stop()
    (deal,) = await b.drain_closed()
    assert deal.reason == "breakeven"
    await b.disconnect()


async def test_failed_move_keeps_the_old_stop() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy())
    ex.fail_oco = 2
    with pytest.raises(OrderRejected) as e:
        await b.modify_order(pos.id, D("99500"), None)
    assert e.value.code == "modify_failed"
    assert pos.sl == D("99000")
    legs = {o["clientOrderId"]: o for o in ex.open_orders()}
    assert D(legs[f"{pos.id}-s3"]["stopPrice"]) == D("99000")
    await b.disconnect()


async def test_stop_cancelled_outside_the_app_is_put_back() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy())
    ex.m_orderList_cancel({"listClientOrderId": f"{pos.id}-o1"})  # e.g. in the Binance app
    assert await b.drain_closed() == []
    assert {o["clientOrderId"] for o in ex.open_orders()} == {f"{pos.id}-s2", f"{pos.id}-t2"}
    await b.disconnect()


async def test_positions_are_rebuilt_from_the_exchange_after_a_restart() -> None:
    ex = FakeBinanceWs()
    b = await broker(ex)
    pos = await b.place_order(buy(coid="m-aaaaaaaaaaaaaaaaaaaa"))
    await b.disconnect()

    again = await broker(ex)
    got = again.positions["m-aaaaaaaaaaaaaaaaaaaa"]
    assert (got.volume, got.entry_price, got.sl, got.tp) == (pos.volume, D(100000), D(99000), D(102000))
    assert got.origin == "manual"
    deal = await again.close_position(got.id)
    assert deal.volume == pos.volume and not ex.open_orders()
    await again.disconnect()
