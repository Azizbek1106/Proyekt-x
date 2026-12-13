from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.services.coach import coach
from app.services.stats import ClosedPosition

T0 = datetime(2026, 3, 2, 8, tzinfo=UTC)


def pos(
    i: int,
    profit: str,
    *,
    symbol="EURUSD",
    strategy="trend_pullback",
    origin="robot",
    minutes=30,
    start=None,
    reason=None,
) -> ClosedPosition:
    o = start or T0 + timedelta(hours=i * 3)
    p = Decimal(profit)
    return ClosedPosition(
        f"p{i}",
        symbol,
        "buy",
        strategy,
        origin,
        o,
        o + timedelta(minutes=minutes),
        p,
        Decimal(10),
        [],
        reason or ("tp" if p > 0 else "sl"),
    )


def codes(res):
    return {i["code"] for i in res["insights"]}


def test_small_sample_only_asks_for_more_data():
    res = coach([pos(i, "5") for i in range(4)])
    assert codes(res) == {"collect_more_data"}
    assert res["reliable"] is False


def test_weak_and_strong_symbol_detected():
    ps = [pos(i, "10", symbol="EURUSD") for i in range(6)] + [
        pos(10 + i, "-8", symbol="GBPUSD") for i in range(6)
    ]
    res = coach(ps)
    c = codes(res)
    assert "weak_symbol" in c and "strong_symbol" in c
    weak = next(i for i in res["insights"] if i["code"] == "weak_symbol")
    assert weak["params"]["name"] == "GBPUSD" and weak["level"] == "warn"
    # warnings are listed first
    assert res["insights"][0]["level"] == "warn"


def test_small_wins_big_losses_and_holding_losers():
    ps = [pos(i, "2", minutes=10) for i in range(14)] + [pos(20 + i, "-9", minutes=120) for i in range(6)]
    c = codes(coach(ps))
    assert "small_wins_big_losses" in c
    assert "holding_losers" in c


def test_revenge_trading_after_losses():
    ps = []
    t = T0
    for i in range(8):
        loss = pos(2 * i, "-5", start=t, minutes=20)
        rev = pos(2 * i + 1, "-6", origin="manual", start=loss.close_time + timedelta(minutes=5), minutes=20)
        ps += [loss, rev]
        t = rev.close_time + timedelta(hours=5)
    res = coach(ps)
    assert "revenge_trading" in codes(res)
    assert "loss_streak_now" in codes(res)


def test_clean_history_has_no_red_flags():
    ps = [pos(i, "6" if i % 3 else "-3", minutes=30) for i in range(12)]
    res = coach(ps)
    assert all(i["level"] != "warn" for i in res["insights"])
    assert "no_red_flags" in codes(res)
