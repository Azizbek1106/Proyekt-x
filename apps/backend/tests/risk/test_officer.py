"""RiskOfficer tests — each one tries to break a rule."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from app.core.config import Settings
from app.domain.types import AccountInfo, Position, Side, Tick
from app.market.specs import DEFAULT_SPECS, spec_for
from app.risk.guardian import EquityGuardian, GuardLimits
from app.risk.officer import Proposal, RiskLimits, RiskOfficer

NOW = datetime(2026, 3, 2, 10, tzinfo=UTC)
MIDS = {
    "EURUSD": D("1.10000"),
    "GBPUSD": D("1.27000"),
    "USDJPY": D("150.000"),
    "BTCUSDT": D("90000"),
    "XAUUSD": D("2650"),
    "ETHUSDT": D("3000"),
}


def limits(**kw: object) -> RiskLimits:
    base = dict(
        risk_per_trade_pct=D(1),
        small_account_threshold=D(50),
        small_account_max_risk_pct=D("0.1"),
        max_portfolio_risk_pct=D(3),
        max_open_positions=3,
        min_rr=D("1.5"),
        min_free_margin_pct=D(20),
        max_spread_multiplier=D(3),
        allow_martingale=False,
        is_demo=True,
        min_real_deposit=D(10),
        leverage=100,
    )
    base.update(kw)
    return RiskLimits(**base)  # type: ignore[arg-type]


def officer(**kw: object) -> RiskOfficer:
    gd = EquityGuardian(GuardLimits(D(5), D(10)))
    gd.update_equity(NOW, D(1000))
    return RiskOfficer(limits(**kw), gd)


def acct(equity: str = "1000", free: str | None = None) -> AccountInfo:
    e = D(equity)
    return AccountInfo(e, e, D(0), D(free) if free else e)


def tick(sym: str = "EURUSD", spread: str | None = None) -> Tick:
    mid = MIDS[sym]
    sp = D(spread) if spread else DEFAULT_SPECS[sym].typical_spread
    return Tick(sym, NOW, mid - sp / 2, mid + sp / 2)


def evaluate(
    o: RiskOfficer,
    p: Proposal,
    positions: list[Position] | None = None,
    account: AccountInfo | None = None,
    t: Tick | None = None,
    corr: dict[str, dict[str, float]] | None = None,
):  # type: ignore[no-untyped-def]
    return o.evaluate(
        p,
        now=NOW,
        account=account or acct(),
        positions=positions or [],
        spec=spec_for(p.symbol),
        tick=t or tick(p.symbol),
        mids=MIDS,
        specs=DEFAULT_SPECS,
        correlations=corr or {},
    )


def good(sym: str = "EURUSD", side: Side = Side.BUY) -> Proposal:
    if side is Side.BUY:
        return Proposal(sym, side, D("1.10004"), D("1.09800"), D("1.10500"))
    return Proposal(sym, side, D("1.09996"), D("1.10200"), D("1.09500"))


def codes(decision) -> dict[str, bool]:  # type: ignore[no-untyped-def]
    return {c.code: c.ok for c in decision.checks}


def test_valid_order_approved() -> None:
    d = evaluate(officer(), good())
    assert d.approved, d.to_dict()
    assert d.volume > 0 and d.risk_amount <= D(10)


@pytest.mark.parametrize("sl", [None, D("1.10100")])
def test_missing_or_wrong_side_stop_rejected(sl: D | None) -> None:
    p = good()
    p.sl = sl
    d = evaluate(officer(), p)
    assert not d.approved and codes(d)["stop_loss"] is False


def test_low_reward_risk_rejected() -> None:
    p = good()
    p.tp = D("1.10200")  # ~1R
    d = evaluate(officer(), p)
    assert not d.approved and codes(d)["min_rr"] is False


def test_robot_requires_take_profit() -> None:
    p = good()
    p.tp = None
    assert not evaluate(officer(), p).approved
    p.origin = "manual"
    assert evaluate(officer(), p).approved


def test_max_open_positions() -> None:
    pos = [
        Position(str(i), s, Side.BUY, D("0.01"), MIDS[s], MIDS[s] * D("0.99"), None, NOW)
        for i, s in enumerate(["GBPUSD", "USDJPY", "XAUUSD"])
    ]
    d = evaluate(officer(), good(), positions=pos)
    assert codes(d)["max_open_positions"] is False


def test_no_stacking_same_symbol() -> None:
    pos = [Position("1", "EURUSD", Side.BUY, D("0.01"), D("1.1010"), D("1.0990"), None, NOW)]
    d = evaluate(officer(), good(), positions=pos)
    assert codes(d)["no_stacking"] is False


def test_spread_spike_rejected() -> None:
    d = evaluate(officer(), good(), t=tick(spread="0.00050"))
    assert codes(d)["spread"] is False


def test_correlated_exposure_capped() -> None:
    corr = {"EURUSD": {"GBPUSD": 0.9, "EURUSD": 1.0}, "GBPUSD": {"EURUSD": 0.9}}
    # existing long GBPUSD risking ~ $25 → new long EURUSD risking ~$10 → $35 > $30 cap
    pos = [Position("1", "GBPUSD", Side.BUY, D("0.10"), D("1.27000"), D("1.26750"), None, NOW)]
    d = evaluate(officer(), good(), positions=pos, corr=corr)
    assert codes(d)["portfolio_risk"] is False
    # opposite direction on a positively correlated pair is a hedge → allowed
    d2 = evaluate(officer(), good(side=Side.SELL), positions=pos, corr=corr)
    assert codes(d2)["portfolio_risk"] is True


def test_insufficient_free_margin() -> None:
    d = evaluate(officer(), good(), account=AccountInfo(D(1000), D(1000), D(900), D(100)))
    assert codes(d)["free_margin"] is False


def test_small_account_caps_risk_and_requires_2r() -> None:
    o = officer()
    p = Proposal("BTCUSDT", Side.BUY, D("90000"), D("89000"), D("91600"))  # 1.6R
    d = evaluate(o, p, account=acct("40"))
    assert codes(d)["min_rr"] is False  # small accounts need ≥ 2R
    p.tp = D("92500")
    d = evaluate(o, p, account=acct("40"))
    assert d.approved, d.to_dict()
    assert d.risk_amount <= D("40") * D("0.001")  # 0.1% cap


def test_small_account_default_follows_safety_rule() -> None:
    # CLAUDE.md rule 4: a $10 account risks at most 0.1% per trade
    assert Settings.model_fields["SMALL_ACCOUNT_MAX_RISK_PCT"].default == D("0.1")
    assert Settings.model_fields["SMALL_ACCOUNT_THRESHOLD_USD"].default >= D("10")


def test_guardian_kill_blocks_everything() -> None:
    o = officer()
    o.guardian.kill()
    d = evaluate(o, good())
    assert not d.approved and codes(d)["guardian"] is False


def test_loss_streak_halves_risk() -> None:
    o = officer()
    full = evaluate(o, good()).risk_amount
    for _ in range(3):
        o.guardian.record_result(NOW, D(-1))
    half = evaluate(o, good()).risk_amount
    assert half <= full / 2 + D("0.5")


def test_real_mode_min_deposit() -> None:
    d = evaluate(
        officer(is_demo=False),
        Proposal("BTCUSDT", Side.BUY, D("90000"), D("89000"), D("93000")),
        account=acct("5"),
    )
    assert codes(d)["min_real_deposit"] is False


def test_manual_fixed_volume_cannot_exceed_risk() -> None:
    p = good()
    p.origin, p.volume = "manual", D("1.00")  # 1 lot × 20 pips = $200 ≫ $10
    d = evaluate(officer(), p)
    assert codes(d)["risk_per_trade"] is False


def test_requested_risk_cannot_exceed_configured() -> None:
    p = good()
    p.risk_pct = D(2)
    d = evaluate(officer(), p)
    assert d.risk_amount <= D(10)
