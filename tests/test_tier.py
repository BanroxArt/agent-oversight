"""The OCC table's illustrative use cases, and monotonicity over every factor combination."""

from __future__ import annotations

import itertools

import pytest

from agentoversight.manifest import Risk
from agentoversight.model import Autonomy, DataSensitivity, Decision, Explainability, Impact, Reversibility
from agentoversight.tier import compute_tier, effective_reversibility, tier_for

from .conftest import manifest


def risk(
    decision: str,
    rev: str,
    impact: str,
    autonomy: str,
    data: str = "confidential",
    customer: bool = False,
) -> Risk:
    return Risk(
        Decision(decision),
        Reversibility(rev),
        Impact(impact),
        Autonomy(autonomy),
        DataSensitivity(data),
        Explainability.TRACEABLE,
        customer,
        None,
    )


@pytest.mark.parametrize(
    ("label", "r", "tier"),
    [
        ("autonomous payment agent", risk("action", "irreversible", "high", "autonomous", "personal"), 1),
        ("real-time credit decisioning", risk("decide", "hard", "high", "autonomous", "personal", True), 1),
        ("fraud-hold release", risk("action", "irreversible", "high", "on-the-loop", "personal"), 1),
        ("SI-assisted underwriting", risk("decide", "hard", "high", "on-the-loop", "personal"), 2),
        ("AML alert disposition", risk("decide", "hard", "moderate", "on-the-loop", "personal"), 2),
        ("agent-initiated customer communications", risk("action", "hard", "moderate", "on-the-loop"), 2),
        ("credit memo summarization", risk("decide", "reversible", "moderate", "in-the-loop"), 3),
        ("agent-assisted research", risk("inform", "reversible", "low", "in-the-loop", "confidential"), 3),
        ("general employee Q&A", risk("inform", "reversible", "low", "in-the-loop", "internal"), 4),
    ],
)
def test_table_examples(label: str, r: Risk, tier: int) -> None:
    assert compute_tier(r).tier == tier, label


def test_payment_with_person_on_every_call_is_not_tier_3() -> None:
    # Direct action is never "decision support", even with a person approving each call.
    assert compute_tier(risk("action", "irreversible", "high", "in-the-loop")).tier == 2


def test_tool_reversibility_raises_the_case() -> None:
    m = manifest(risk__reversibility="reversible")
    assert effective_reversibility(m) is Reversibility.IRREVERSIBLE  # the wire tool
    assert tier_for(m).tier == 1


ORDERS = {
    "decision": list(Decision),
    "rev": [Reversibility.REVERSIBLE, Reversibility.HARD, Reversibility.IRREVERSIBLE],
    "impact": [Impact.LOW, Impact.MODERATE, Impact.HIGH],
    "autonomy": [Autonomy.IN_THE_LOOP, Autonomy.ON_THE_LOOP, Autonomy.AUTONOMOUS],
    "data": list(DataSensitivity),
    "customer": [False, True],
}


def _risk(combo: tuple[object, ...]) -> Risk:
    d, rv, i, a, ds, cf = combo
    assert isinstance(cf, bool)
    return Risk(d, rv, i, a, ds, Explainability.TRACEABLE, cf, None)  # type: ignore[arg-type]


def test_raising_any_factor_never_lowers_the_tier() -> None:
    axes = list(ORDERS.values())
    checked = 0
    for combo in itertools.product(*axes):
        base = compute_tier(_risk(combo)).tier
        for k, axis in enumerate(axes):
            pos = axis.index(combo[k])  # type: ignore[arg-type]
            if pos + 1 < len(axis):
                up = list(combo)
                up[k] = axis[pos + 1]
                assert compute_tier(_risk(tuple(up))).tier <= base, (combo, k)
                checked += 1
    assert checked == 2538


def test_every_tier_is_reachable_and_explained() -> None:
    seen = {}
    for combo in itertools.product(*ORDERS.values()):
        res = compute_tier(_risk(combo))
        seen[res.tier] = res
        assert res.reasons
    assert sorted(seen) == [1, 2, 3, 4]
    assert all(b.startswith("not Tier") for b in seen[2].blockers)
