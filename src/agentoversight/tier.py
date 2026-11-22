"""Composite risk tier, read from the OCC framework's illustrative table (section 3.2).

The framework gives four illustrative tiers and the factors behind them; it gives no formula. This
module turns the table's profile column into explicit conditions:

* Tier 1, Critical: direct action, low or no reversibility, high impact, autonomous or partially
  autonomous. "Direct" includes an autonomous decision, because the table puts real-time credit
  decisioning in Tier 1.
* Tier 4, Low: informs only, no customer or financial data, low impact, not customer-facing, a
  person controls every use.
* Tier 3, Moderate: decision support, a person approves every output, no personal data,
  reversible.
* Tier 2, High: everything else.

Tier 1 is checked first, then 4, then 3. A use case that fits no lower tier lands in Tier 2, so
missing comfort pushes a case up, never down. Raising any single factor can never lower the tier;
the test suite checks that property for every combination.
"""

from __future__ import annotations

from dataclasses import dataclass

from agentoversight.manifest import Manifest, Risk
from agentoversight.model import (
    Autonomy,
    DataSensitivity,
    Decision,
    Explainability,
    Impact,
    Provenance,
    Reversibility,
)

TIER_NAMES = {1: "Critical", 2: "High", 3: "Moderate", 4: "Low"}

_REV_ORDER = [Reversibility.REVERSIBLE, Reversibility.HARD, Reversibility.IRREVERSIBLE]


@dataclass(frozen=True)
class TierResult:
    tier: int
    reasons: tuple[str, ...]
    blockers: tuple[str, ...]
    uncertainty: tuple[str, ...]

    @property
    def name(self) -> str:
        return TIER_NAMES[self.tier]


def effective_reversibility(m: Manifest) -> Reversibility:
    """The worst of the use case's stated reversibility and any tool's."""
    worst = m.risk.reversibility
    for t in m.tools:
        if t.reversibility is not None and _REV_ORDER.index(t.reversibility) > _REV_ORDER.index(worst):
            worst = t.reversibility
    return worst


def is_direct(risk: Risk) -> bool:
    return risk.decision is Decision.ACTION or (
        risk.decision is Decision.DECIDE and risk.autonomy is Autonomy.AUTONOMOUS
    )


def compute_tier(risk: Risk, reversibility: Reversibility | None = None) -> TierResult:
    rev = reversibility or risk.reversibility
    t1 = {
        "takes direct action (or decides autonomously)": is_direct(risk),
        "low or no reversibility": rev is not Reversibility.REVERSIBLE,
        "high impact": risk.impact is Impact.HIGH,
        "autonomous or partially autonomous": risk.autonomy is not Autonomy.IN_THE_LOOP,
    }
    t4 = {
        "informs only": risk.decision is Decision.INFORM,
        "no customer or financial data": risk.data_sensitivity
        in (DataSensitivity.NONE, DataSensitivity.INTERNAL),
        "low impact": risk.impact is Impact.LOW,
        "not customer-facing": not risk.customer_facing,
        "a person controls every use": risk.autonomy is Autonomy.IN_THE_LOOP,
    }
    t3 = {
        "decision support, no direct action": risk.decision in (Decision.INFORM, Decision.DECIDE),
        "a person approves every output": risk.autonomy is Autonomy.IN_THE_LOOP,
        "no personal data": risk.data_sensitivity is not DataSensitivity.PERSONAL,
        "reversible": rev is Reversibility.REVERSIBLE,
    }
    uncertainty: list[str] = []
    if risk.explainability is not Explainability.TRACEABLE:
        uncertainty.append(f"explainability is {risk.explainability.value}")
    if risk.customer_facing:
        uncertainty.append("customer-facing")
    if all(t1.values()):
        return TierResult(1, tuple(t1), (), tuple(uncertainty))
    if all(t4.values()):
        return TierResult(4, tuple(t4), (), tuple(uncertainty))
    if all(t3.values()):
        blockers4 = tuple(f"not Tier 4: {k}" for k, v in t4.items() if not v)
        return TierResult(3, tuple(t3), blockers4, tuple(uncertainty))
    blockers = tuple(f"not Tier 3: {k}" for k, v in t3.items() if not v)
    reasons = tuple(f"not Tier 1: {k}" for k, v in t1.items() if not v)
    return TierResult(2, reasons, blockers, tuple(uncertainty))


def tier_for(m: Manifest) -> TierResult:
    res = compute_tier(m.risk, effective_reversibility(m))
    extra = list(res.uncertainty)
    if m.provenance is Provenance.VENDOR_HOSTED:
        extra.append("vendor-hosted model")
    return TierResult(res.tier, res.reasons, res.blockers, tuple(extra))
