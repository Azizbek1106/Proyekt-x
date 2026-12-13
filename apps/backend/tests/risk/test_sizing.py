from __future__ import annotations

import random
from decimal import Decimal as D

from app.market.specs import spec_for
from app.risk.kelly import kelly
from app.risk.of_ruin import risk_of_ruin
from app.risk.sizing import position_size, quote_to_account_rate


def test_eurusd_10_dollar_risk() -> None:
    spec = spec_for("EURUSD")
    # $1000 × 1% = $10 risk, 20 pip stop → $10 / (20 pips × $10/pip + $7 commission) ≈ 0.048 → 0.04 lots
    r = position_size(D(1000), D(1), D("1.10000"), D("1.09800"), spec, D(1))
    assert r.ok and r.volume == D("0.04")
    assert r.risk_amount <= r.budget


def test_btc_5_dollar_risk() -> None:
    spec = spec_for("BTCUSDT")
    r = position_size(D(500), D(1), D(100000), D(99000), spec, D(1))
    assert r.ok
    assert r.risk_amount <= D(5)
    assert r.volume == D("0.00462")  # 5 / (1000 + 2×0.0004×100000) = 0.00462...


def test_xauusd_3_dollar_risk() -> None:
    spec = spec_for("XAUUSD")
    r = position_size(D(300), D(1), D("2650.00"), D("2649.00"), spec, D(1))
    # 1$ move × 100oz = $100/lot + $7 commission → 3/107 = 0.028 → 0.02
    assert r.volume == D("0.02") and r.risk_amount <= D(3)


def test_jpy_pair_conversion() -> None:
    spec = spec_for("USDJPY")
    rate = quote_to_account_rate(spec, {"USDJPY": D("150")})
    assert rate == D(1) / D(150)
    r = position_size(D(10000), D(1), D("150.000"), D("149.700"), spec, rate)
    # 0.30 JPY × 100000 / 150 = $200/lot + $7 → 100/207 = 0.48
    assert r.volume == D("0.48")


def test_ten_dollar_account_skips_instead_of_rounding_up() -> None:
    spec = spec_for("EURUSD")
    r = position_size(D(10), D("0.2"), D("1.10000"), D("1.09800"), spec, D(1))
    assert not r.ok and r.skipped == "below_min_volume"
    assert r.min_equity_needed is not None and r.min_equity_needed > D(10)


def test_never_exceeds_budget_randomised() -> None:
    rng = random.Random(3)
    for sym, price in (("EURUSD", 1.1), ("BTCUSDT", 90000.0), ("XAUUSD", 2600.0), ("ETHUSDT", 3000.0)):
        spec = spec_for(sym)
        for _ in range(300):
            eq = D(str(round(rng.uniform(20, 100000), 2)))
            risk = D(str(round(rng.uniform(0.1, 2), 2)))
            entry = D(str(price))
            stop = entry * (1 - D(str(round(rng.uniform(0.001, 0.03), 4))))
            r = position_size(eq, risk, entry, stop, spec, D(1))
            if r.ok:
                assert r.risk_amount <= r.budget, (sym, eq, risk)
                assert r.volume % spec.volume_step == 0


def test_invalid_stop() -> None:
    assert position_size(D(1000), D(1), D(1), D(1), spec_for("EURUSD"), D(1)).skipped == "invalid_stop"


def test_kelly_is_quarter_and_capped() -> None:
    rs = [D(2)] * 60 + [D(-1)] * 40  # W=0.6, R=2 → full = 0.4 → quarter = 0.1
    k = kelly(rs)
    assert k.full_kelly == D("0.4") and k.fraction == D("0.100") and k.reliable
    k2 = kelly([D(10)] * 90 + [D(-1)] * 10)
    assert k2.fraction <= D("0.25")
    assert kelly([D(-1)] * 10).fraction == 0


def test_risk_of_ruin_monotonic_in_risk() -> None:
    rs = [2.0] * 35 + [-1.0] * 65  # negative edge
    low = risk_of_ruin(rs, 0.5)
    high = risk_of_ruin(rs, 5.0)
    assert low is not None and high is not None
    assert high.probability > low.probability
    good = risk_of_ruin([2.0] * 50 + [-1.0] * 50, 1.0)
    assert good is not None and good.probability < 0.05
