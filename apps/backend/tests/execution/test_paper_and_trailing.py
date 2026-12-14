from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from app.brokers.paper import PaperBroker
from app.domain.types import OrderRejected, OrderRequest, Position, Side
from app.execution.trailing import ManageConfig, ModifySL, PartialClose, manage
from app.market.simulator import MarketSimulator
from app.market.specs import spec_for


@pytest.fixture
def broker() -> PaperBroker:
    sim = MarketSimulator(["EURUSD", "BTCUSDT"], seed=3, history_minutes=600)
    return PaperBroker(sim, D(1000), 100, seed=1, max_slippage_ticks=0)


def req(
    b: PaperBroker, side: Side = Side.BUY, sl_off: str = "0.0020", tp_off: str = "0.0040", coid: str = "c1"
) -> OrderRequest:
    t = b.sim.tick("EURUSD")
    px = t.price_for(side)
    return OrderRequest(
        "EURUSD",
        side,
        D("0.10"),
        px - side.sign * D(sl_off),
        px + side.sign * D(tp_off),
        coid,
        initial_risk=D(20),
    )


async def test_fill_at_ask_and_commission(broker: PaperBroker) -> None:
    ask = broker.sim.tick("EURUSD").ask
    pos = await broker.place_order(req(broker))
    assert pos.entry_price == ask
    assert broker.balance == D(1000) - D("0.35")  # 3.5/lot × 0.1


async def test_stop_loss_required_and_validated(broker: PaperBroker) -> None:
    r = req(broker)
    r.sl = r.tp  # wrong side
    with pytest.raises(OrderRejected) as e:
        await broker.place_order(r)
    assert e.value.code == "invalid_stops"


async def test_duplicate_client_order_id(broker: PaperBroker) -> None:
    await broker.place_order(req(broker, coid="dup"))
    with pytest.raises(OrderRejected):
        await broker.place_order(req(broker, coid="dup"))


async def test_sl_hit_closes_with_expected_loss(broker: PaperBroker) -> None:
    pos = await broker.place_order(req(broker))
    st = broker.sim.states["EURUSD"]
    st.price = float(pos.sl) - 0.0005  # gap through the stop
    deals = broker.process_protection()
    assert len(deals) == 1 and deals[0].reason == "sl"
    assert deals[0].exit_price <= pos.sl  # gap → worse fill
    assert deals[0].profit < 0
    assert not broker.positions


async def test_tp_hit(broker: PaperBroker) -> None:
    pos = await broker.place_order(req(broker, side=Side.SELL))
    broker.sim.states["EURUSD"].price = float(pos.tp) - 0.001
    deals = broker.process_protection()
    assert deals[0].reason == "tp" and deals[0].exit_price == pos.tp and deals[0].profit > 0


async def test_partial_close_keeps_remainder(broker: PaperBroker) -> None:
    pos = await broker.place_order(req(broker))
    deal = await broker.close_position(pos.id, D("0.05"), "partial")
    assert deal.partial and deal.volume == D("0.05")
    assert broker.positions[pos.id].volume == D("0.05")


async def test_equity_includes_unrealized(broker: PaperBroker) -> None:
    pos = await broker.place_order(req(broker))
    broker.sim.states["EURUSD"].price = float(pos.entry_price) + 0.0010
    a = await broker.account_info()
    assert a.equity > a.balance
    assert a.margin_used > 0


def _pos(side: Side = Side.BUY) -> Position:
    entry = D("1.10000")
    return Position(
        "p",
        "EURUSD",
        side,
        D("0.10"),
        entry,
        entry - side.sign * D("0.0020"),
        entry + side.sign * D("0.0040"),
        datetime(2026, 1, 1, tzinfo=UTC),
        initial_volume=D("0.10"),
        initial_sl=entry - side.sign * D("0.0020"),
    )


def test_breakeven_and_partial_at_1r() -> None:
    spec = spec_for("EURUSD")
    acts = manage(_pos(), D("1.10200"), D("0.0010"), spec, ManageConfig())
    assert any(isinstance(a, PartialClose) and a.volume == D("0.05") for a in acts)
    assert any(isinstance(a, ModifySL) and a.reason == "breakeven" and a.new_sl == D("1.10000") for a in acts)


def test_nothing_before_1r() -> None:
    assert manage(_pos(), D("1.10150"), D("0.0010"), spec_for("EURUSD"), ManageConfig()) == []


def test_trailing_only_tightens() -> None:
    spec = spec_for("EURUSD")
    p = _pos()
    p.sl, p.breakeven_done, p.partial_done = D("1.10000"), True, True
    acts = manage(p, D("1.10300"), D("0.0010"), spec, ManageConfig())  # 75% to TP
    trail = [a for a in acts if isinstance(a, ModifySL)]
    assert trail and trail[0].new_sl == D("1.10200")
    p.sl = trail[0].new_sl
    # price falls back: stop must not loosen
    assert not [
        a for a in manage(p, D("1.10250"), D("0.0010"), spec, ManageConfig()) if isinstance(a, ModifySL)
    ]


def test_short_side_mirror() -> None:
    acts = manage(_pos(Side.SELL), D("1.09800"), D("0.0010"), spec_for("EURUSD"), ManageConfig())
    be = [a for a in acts if isinstance(a, ModifySL)]
    assert be and be[0].new_sl == D("1.10000")


async def test_paper_order_book_is_simulated_and_well_formed(broker: PaperBroker) -> None:
    book = await broker.get_order_book("EURUSD", depth=10)
    tick = broker.sim.tick("EURUSD")
    spec = broker.spec("EURUSD")
    assert book.simulated is True
    assert len(book.bids) == len(book.asks) == 10
    assert book.bids[0][0] == tick.bid and book.asks[0][0] == tick.ask
    bid_px = [p for p, _ in book.bids]
    ask_px = [p for p, _ in book.asks]
    assert bid_px == sorted(bid_px, reverse=True) and ask_px == sorted(ask_px)
    assert max(bid_px) < min(ask_px)
    for _, vol in book.bids + book.asks:
        assert vol >= spec.min_volume
        assert vol % spec.volume_step == 0
    # stable within the same second (no flicker between polls)
    again = await broker.get_order_book("EURUSD", depth=10)
    assert again.to_dict() == book.to_dict()


async def test_snapshot_survives_restart(broker: PaperBroker) -> None:
    """The demo account outlives the process (phone app closed, server updated)."""
    keep = await broker.place_order(req(broker, coid="keep"))
    gone = await broker.place_order(req(broker, coid="gone"))
    await broker.close_position(gone.id)
    broker.sim.states["EURUSD"].price = float(keep.entry_price) + 0.0007
    snap = broker.snapshot()

    fresh = PaperBroker(MarketSimulator(["EURUSD", "BTCUSDT"], seed=3, history_minutes=900), D(1000), 100)
    fresh.restore(snap)
    assert fresh.balance == broker.balance and fresh.balance != D(1000)
    [pos] = fresh.positions.values()
    assert (pos.id, pos.entry_price, pos.sl, pos.tp, pos.side, pos.open_time) == (
        keep.id,
        keep.entry_price,
        keep.sl,
        keep.tp,
        keep.side,
        keep.open_time,
    )
    assert [d.position_id for d in fresh.history] == [gone.id]
    # the market continues where it was: no jump for the open position, history ends at that price
    st = fresh.sim.states["EURUSD"]
    assert st.price == float(keep.entry_price) + 0.0007
    assert abs(st.c[-1] - st.price) / st.price < 0.01
    with pytest.raises(OrderRejected):
        await fresh.place_order(req(fresh, coid="keep"))  # idempotency survives too
    fresh.sim.states["EURUSD"].price = float(pos.sl) - 0.0005
    assert [d.reason for d in fresh.process_protection()] == ["sl"]


def test_restore_ignores_unknown_versions_and_symbols(broker: PaperBroker) -> None:
    broker.restore({"version": 99, "balance": "5"})
    assert broker.balance == D(1000)
    snap = broker.snapshot()
    snap["positions"] = [{**_dump_pos(), "symbol": "DOGEUSD"}]
    broker.restore(snap)
    assert not broker.positions


def _dump_pos() -> dict[str, object]:
    from app.brokers.paper import _dump

    return _dump(_pos())
