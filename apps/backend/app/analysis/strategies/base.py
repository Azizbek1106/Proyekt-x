"""Strategy interface. Strategies are pure: MarketContext in → Setup out."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.analysis.context import MarketContext
from app.domain.types import Reason, Side


@dataclass(slots=True)
class Setup:
    side: Side
    entry: float
    sl: float
    tp: float
    base_score: int  # 0..40 — quality of the raw setup
    reasons: list[Reason] = field(default_factory=list)


class Strategy(ABC):
    name: str = "base"
    title: dict[str, str] = {}
    description: dict[str, str] = {}
    regimes: frozenset[str] = frozenset()
    experimental: bool = False

    @abstractmethod
    def setup(self, ctx: MarketContext) -> Setup | None:
        """Return a trade setup on the LAST closed candle of ctx.df, or None."""

    def info(self) -> dict[str, object]:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "regimes": sorted(self.regimes),
            "experimental": self.experimental,
        }

    # helpers ------------------------------------------------------------
    @staticmethod
    def bracket(side: Side, entry: float, sl: float, rr: float) -> tuple[float, float]:
        risk = abs(entry - sl)
        return sl, entry + side.sign * rr * risk
