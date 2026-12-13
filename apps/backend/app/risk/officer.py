"""RiskOfficer — the single gate every order (robot or manual) must pass.

`evaluate()` runs ALL checks and returns every result, so the UI can show a full pre-trade report.
The order is approved only if every check passes. Nothing is ever sent to a broker without an approval.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.core.config import HARD_MAX_RISK_PER_TRADE_PCT, Settings
from app.domain.types import AccountInfo, Position, Side, SymbolSpec, Tick
from app.risk.guardian import EquityGuardian
from app.risk.portfolio import Exposure, correlated_risk
from app.risk.sizing import (
    RateUnavailable,
    margin_required,
    money_at_risk,
    position_size,
    quote_to_account_rate,
    round_trip_cost_per_lot,
)

ZERO = Decimal(0)
Q2 = Decimal("0.01")


@dataclass(slots=True)
class RiskLimits:
    risk_per_trade_pct: Decimal
    small_account_threshold: Decimal
    small_account_max_risk_pct: Decimal
    max_portfolio_risk_pct: Decimal
    max_open_positions: int
    min_rr: Decimal
    min_free_margin_pct: Decimal
    max_spread_multiplier: Decimal
    allow_martingale: bool
    is_demo: bool
    min_real_deposit: Decimal
    leverage: int

    @classmethod
    def from_settings(cls, s: Settings, overrides: Mapping[str, Any] | None = None) -> RiskLimits:
        o = dict(overrides or {})
        lim = cls(
            risk_per_trade_pct=Decimal(str(o.get("risk_per_trade_pct", s.RISK_PER_TRADE_PCT))),
            small_account_threshold=s.SMALL_ACCOUNT_THRESHOLD_USD,
            small_account_max_risk_pct=s.SMALL_ACCOUNT_MAX_RISK_PCT,
            max_portfolio_risk_pct=Decimal(str(o.get("max_portfolio_risk_pct", s.MAX_PORTFOLIO_RISK_PCT))),
            max_open_positions=int(o.get("max_open_positions", s.MAX_OPEN_POSITIONS)),
            min_rr=Decimal(str(o.get("min_rr", s.MIN_RR_RATIO))),
            min_free_margin_pct=s.MIN_FREE_MARGIN_PCT,
            max_spread_multiplier=s.MAX_SPREAD_MULTIPLIER,
            allow_martingale=s.ALLOW_MARTINGALE,
            is_demo=s.DEMO_MODE,
            min_real_deposit=s.MIN_REAL_DEPOSIT_USD,
            leverage=s.PAPER_LEVERAGE,
        )
        lim.risk_per_trade_pct = min(
            max(lim.risk_per_trade_pct, Decimal("0.01")), HARD_MAX_RISK_PER_TRADE_PCT
        )
        lim.min_rr = max(lim.min_rr, Decimal("1.0"))
        return lim


@dataclass(slots=True)
class Proposal:
    symbol: str
    side: Side
    entry: Decimal  # expected fill (ask for buy, bid for sell)
    sl: Decimal | None
    tp: Decimal | None
    origin: str = "robot"  # robot | manual
    strategy: str = "manual"
    confidence: int | None = None
    risk_pct: Decimal | None = None  # manual override (still capped)
    volume: Decimal | None = None  # manual fixed volume (risk still checked)


@dataclass(slots=True)
class Check:
    code: str
    ok: bool
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "ok": self.ok, "params": {k: str(v) for k, v in self.params.items()}}


@dataclass(slots=True)
class Decision:
    approved: bool
    checks: list[Check]
    volume: Decimal = ZERO
    risk_amount: Decimal = ZERO
    risk_pct: Decimal = ZERO
    rr: Decimal = ZERO
    margin: Decimal = ZERO

    @property
    def rejection(self) -> Check | None:
        return next((c for c in self.checks if not c.ok), None)

    def to_dict(self) -> dict[str, Any]:
        rej = self.rejection
        return {
            "approved": self.approved,
            "rejection": rej.to_dict() if rej else None,
            "checks": [c.to_dict() for c in self.checks],
            "volume": str(self.volume),
            "risk_amount": str(self.risk_amount.quantize(Q2)),
            "risk_pct": str(self.risk_pct.quantize(Decimal("0.001"))),
            "rr": str(self.rr.quantize(Q2)),
            "margin": str(self.margin.quantize(Q2)),
        }


class RiskOfficer:
    def __init__(self, limits: RiskLimits, guardian: EquityGuardian) -> None:
        self.limits = limits
        self.guardian = guardian

    def effective_risk_pct(self, equity: Decimal, requested: Decimal | None) -> Decimal:
        pct = min(
            requested if requested is not None else self.limits.risk_per_trade_pct,
            self.limits.risk_per_trade_pct,
            HARD_MAX_RISK_PER_TRADE_PCT,
        )
        pct *= self.guardian.risk_multiplier
        if equity < self.limits.small_account_threshold:
            pct = min(pct, self.limits.small_account_max_risk_pct)
        return pct

    def evaluate(
        self,
        p: Proposal,
        *,
        now: datetime,
        account: AccountInfo,
        positions: Sequence[Position],
        spec: SymbolSpec,
        tick: Tick,
        mids: Mapping[str, Decimal],
        specs: Mapping[str, SymbolSpec],
        correlations: Mapping[str, Mapping[str, float]],
    ) -> Decision:
        L = self.limits
        checks: list[Check] = []
        equity = account.equity
        small = equity < L.small_account_threshold

        # 1. stop-loss is mandatory and on the correct side
        sl_ok = p.sl is not None and (p.sl < p.entry if p.side is Side.BUY else p.sl > p.entry)
        checks.append(Check("stop_loss", sl_ok, {"sl": p.sl or "-"}))

        # 2. take-profit / reward:risk (net of costs)
        try:
            rate = quote_to_account_rate(spec, mids)
        except RateUnavailable as e:
            checks.append(Check("conversion_rate", False, {"pair": str(e)}))
            return Decision(False, checks)
        rr = ZERO
        tp_required = p.origin == "robot" or small
        if p.tp is None:
            checks.append(Check("take_profit", not tp_required))
        else:
            tp_ok = p.tp > p.entry if p.side is Side.BUY else p.tp < p.entry
            checks.append(Check("take_profit", tp_ok, {"tp": p.tp}))
            if sl_ok and tp_ok and p.sl is not None:
                cost_px = round_trip_cost_per_lot(spec, p.entry, rate) / (spec.contract_size * rate)
                reward = abs(p.tp - p.entry) - cost_px
                risk = abs(p.entry - p.sl) + cost_px
                rr = reward / risk if risk > 0 else ZERO
                min_rr = max(L.min_rr, Decimal(2)) if small else L.min_rr
                checks.append(Check("min_rr", rr >= min_rr, {"rr": rr.quantize(Q2), "min": min_rr}))

        # 3. guardian (loss limits, cooldowns, kill switch, trades/day)
        ok, code = self.guardian.can_trade(now)
        checks.append(Check("guardian", ok, {"state": code}))

        # 4. real-money floor
        if not L.is_demo:
            checks.append(
                Check(
                    "min_real_deposit",
                    equity >= L.min_real_deposit,
                    {"equity": equity.quantize(Q2), "min": L.min_real_deposit},
                )
            )

        # 5. position count
        checks.append(
            Check(
                "max_open_positions",
                len(positions) < L.max_open_positions,
                {"open": len(positions), "max": L.max_open_positions},
            )
        )

        # 6. no averaging down / martingale
        same = [x for x in positions if x.symbol == p.symbol]
        if not L.allow_martingale:
            checks.append(Check("no_stacking", not same, {"symbol": p.symbol}))

        # 7. spread anomaly
        spread_ok = tick.spread <= spec.typical_spread * L.max_spread_multiplier
        checks.append(Check("spread", spread_ok, {"spread": tick.spread, "typical": spec.typical_spread}))

        if not sl_ok or p.sl is None:
            return Decision(False, checks, rr=rr)

        # 8. sizing
        risk_pct = self.effective_risk_pct(equity, p.risk_pct)
        size = position_size(equity, risk_pct, p.entry, p.sl, spec, rate)
        volume = size.volume
        risk_amount = size.risk_amount
        if p.volume is not None and p.volume > 0:
            volume = spec.floor_volume(min(p.volume, spec.max_volume))
            risk_amount = volume * size.loss_per_lot
            within = volume >= spec.min_volume and risk_amount <= size.budget * Decimal("1.0001")
            checks.append(
                Check(
                    "risk_per_trade",
                    within,
                    {
                        "risk": risk_amount.quantize(Q2),
                        "budget": size.budget.quantize(Q2),
                        "risk_pct": risk_pct,
                    },
                )
            )
        else:
            checks.append(
                Check(
                    "position_size",
                    size.ok,
                    {
                        "volume": volume,
                        "risk": risk_amount.quantize(Q2),
                        "budget": size.budget.quantize(Q2),
                        "risk_pct": risk_pct,
                        "reason": size.skipped or "ok",
                        "min_equity": size.min_equity_needed or "-",
                    },
                )
            )
        if volume <= 0:
            return Decision(False, checks, rr=rr, risk_pct=risk_pct)

        # 9. margin: free margin after the order must stay ≥ MIN_FREE_MARGIN_PCT of equity
        margin = margin_required(volume, p.entry, spec, rate, account.leverage)
        free_after = account.free_margin - margin
        need = equity * L.min_free_margin_pct / 100
        checks.append(
            Check(
                "free_margin",
                free_after >= need,
                {"free_after": free_after.quantize(Q2), "min": need.quantize(Q2)},
            )
        )

        # 10. correlated portfolio risk
        exposures: list[Exposure] = []
        for pos in positions:
            ps = specs.get(pos.symbol)
            if ps is None:
                continue
            try:
                r = quote_to_account_rate(ps, mids)
            except RateUnavailable:
                continue
            exposures.append(
                Exposure(
                    pos.symbol,
                    pos.side.sign,
                    money_at_risk(pos.entry_price, pos.sl, pos.volume, pos.side.sign, ps, r),
                )
            )
        total = correlated_risk(Exposure(p.symbol, p.side.sign, risk_amount), exposures, correlations)
        cap = equity * L.max_portfolio_risk_pct / 100
        checks.append(
            Check("portfolio_risk", total <= cap, {"total": total.quantize(Q2), "cap": cap.quantize(Q2)})
        )

        approved = all(c.ok for c in checks)
        return Decision(
            approved,
            checks,
            volume,
            risk_amount,
            (risk_amount / equity * 100) if equity > 0 else ZERO,
            rr,
            margin,
        )
