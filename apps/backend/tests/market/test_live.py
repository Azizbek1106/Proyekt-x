"""Live market state: history snapshot + 1m stream folding, quotes, freshness (no network)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from app.brokers.paper import PaperBroker
from app.domain.types import Candle, OrderRejected, OrderRequest, Side
from app.market.live import STALE_AFTER_SEC, LiveMarket, MarketDataUnavailable

T0 = 1_765_000_800  # a 15m boundary (epoch seconds)


class Clock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def c(t: int, o: float, h: float, lo: float, cl: float, v: float) -> Candle:
    return Candle(datetime.fromtimestamp(t, UTC), o, h, lo, cl, v)


def market(clock: Clock | None = None) -> LiveMarket:
    return LiveMarket(["BTCUSDT", "EURUSD"], clock=clock or Clock(), timeframes={"1m": 60, "15m": 900})


def loaded(clock: Clock | None = None) -> LiveMarket:
    m = market(clock)
    # minutes T0..T0+4 (the last one is forming), and the forming 15m candle that already counts them
    ones = [c(T0 + 60 * i, 100 + i, 101 + i, 99 + i, 100.5 + i, 10) for i in range(5)]
    m.load_history("BTCUSDT", "1m", ones)
    m.load_history("BTCUSDT", "15m", [c(T0 - 900, 90, 95, 89, 99, 500), c(T0, 100, 105, 99, 104.5, 50)])
    return m


def test_only_listed_crypto_symbols_and_no_price_before_data() -> None:
    m = LiveMarket(["BTCUSDT", "EURUSD", "NOPE"], clock=Clock())
    assert m.symbols() == ["BTCUSDT"]
    with pytest.raises(MarketDataUnavailable):
        m.tick("BTCUSDT")


def test_snapshot_then_stream_does_not_double_count_volume() -> None:
    m = loaded()
    # the snapshot's forming minute closes: its volume is already inside the 15m candle
    m.on_kline("BTCUSDT", c(T0 + 240, 104, 106, 103, 105, 12), closed=True)
    cur = m.candles("BTCUSDT", "15m", include_current=True)[-1]
    assert (cur.high, cur.close, cur.volume) == (106, 105, 50)
    # a new minute: counted while forming, folded once when it closes
    m.on_kline("BTCUSDT", c(T0 + 300, 105, 107, 104, 106, 7), closed=False)
    assert m.candles("BTCUSDT", "15m", include_current=True)[-1].volume == 57
    m.on_kline("BTCUSDT", c(T0 + 300, 105, 108, 104, 107, 9), closed=True)
    cur = m.candles("BTCUSDT", "15m", include_current=True)[-1]
    assert (cur.high, cur.close, cur.volume) == (108, 107, 59)
    ones = m.candles("BTCUSDT", "1m", 100)
    assert [int(x.time.timestamp()) for x in ones][-2:] == [T0 + 240, T0 + 300]
    assert ones[-1].volume == 9


def test_new_bucket_closes_the_previous_candle() -> None:
    m = loaded()
    m.on_kline("BTCUSDT", c(T0 + 900, 110, 111, 109, 110.5, 3), closed=False)  # first minute of the next 15m
    closed = m.candles("BTCUSDT", "15m")
    assert int(closed[-1].time.timestamp()) == T0  # the old forming candle is now closed
    cur = m.candles("BTCUSDT", "15m", include_current=True)[-1]
    assert int(cur.time.timestamp()) == T0 + 900 and cur.open == 110 and cur.volume == 3
    # the missed close of minute T0+240 was applied when the next minute started
    assert int(m.candles("BTCUSDT", "1m")[-1].time.timestamp()) == T0 + 240


def test_quote_uses_real_depth_and_goes_stale() -> None:
    clock = Clock()
    m = loaded(clock)
    t = m.tick("BTCUSDT")
    assert t.ask > t.bid  # no depth yet: last price on both sides
    m.on_depth("BTCUSDT", [(D("104.10"), D("2")), (D("104.00"), D("1"))], [(D("104.20"), D("3"))])
    t = m.tick("BTCUSDT")
    assert (t.bid, t.ask) == (D("104.10"), D("104.20"))
    book = m.order_book("BTCUSDT")
    assert book is not None and not book.simulated and book.bids[0] == (D("104.10"), D("2"))
    assert m.is_fresh("BTCUSDT") and m.fresh()
    clock.t += STALE_AFTER_SEC + 1
    assert not m.is_fresh("BTCUSDT") and not m.fresh()
    assert m.info()["fresh"] is False


def test_connecting_is_not_stale_until_the_grace_period_ends() -> None:
    clock = Clock()
    m = market(clock)
    assert m.fresh()  # nothing received yet, just started
    clock.t += 60
    assert not m.fresh()


async def test_paper_broker_trades_only_on_fresh_real_prices() -> None:
    clock = Clock()
    m = loaded(clock)
    broker = PaperBroker(m, D(1000), 10, max_slippage_ticks=0)
    assert [s.symbol for s in broker.symbols()] == ["BTCUSDT"]
    req = OrderRequest("BTCUSDT", Side.BUY, D("0.001"), sl=D("90"), tp=D("130"), client_order_id="a1")
    m.on_depth("BTCUSDT", [(D("104.10"), D("2"))], [(D("104.20"), D("3"))])
    pos = await broker.place_order(req)
    assert pos.entry_price == D("104.20")
    clock.t += STALE_AFTER_SEC + 1
    with pytest.raises(OrderRejected) as e:
        await broker.place_order(
            OrderRequest("BTCUSDT", Side.BUY, D("0.001"), sl=D("90"), tp=None, client_order_id="a2")
        )
    assert e.value.code == "stale_price"
    deal = await broker.close_position(pos.id, reason="kill")  # closing still works on the last price
    assert deal.exit_price == D("104.10")
    assert broker.snapshot()["prices"] == {"BTCUSDT": 104.5}


async def test_engine_enters_safe_mode_when_live_prices_stop(settings) -> None:  # type: ignore[no-untyped-def]
    from app.core.db import Database
    from app.core.events import EventBus
    from app.execution.deck import State
    from app.execution.engine import TradingEngine

    clock = Clock()
    m = loaded(clock)
    db = Database(settings.database_url)
    await db.create_all()
    eng = TradingEngine(settings, PaperBroker(m, D(1000), 10), EventBus(), db)
    m.on_depth("BTCUSDT", [(D("104.10"), D("2"))], [(D("104.20"), D("3"))])
    assert eng._data_fresh()
    assert eng._paper_key() == "paper_account:binance"  # real-price demo money is its own account
    assert eng.market_info()["source"] == "binance"
    await eng.cycle()  # BOOT → standby
    clock.t += STALE_AFTER_SEC + 1
    eng.deck.cycle_ok(connected=True, data_fresh=eng._data_fresh())
    assert eng.deck.state is State.SAFE_MODE and eng.deck.fault and eng.deck.fault["reason"] == "data_stale"
    await db.dispose()


def test_settings_pick_live_symbols_and_factory_builds_the_binance_market(settings) -> None:  # type: ignore[no-untyped-def]
    from app.brokers.factory import create_broker

    s = settings.model_copy(update={"MARKET_DATA": "binance"})
    assert s.symbols == ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"]
    broker = create_broker(s)
    assert isinstance(broker, PaperBroker) and broker.market.source == "binance"
    assert [x.symbol for x in broker.symbols()] == s.symbols
