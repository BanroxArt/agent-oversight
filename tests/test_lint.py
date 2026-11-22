from __future__ import annotations

from agentoversight.lint import diff_versions, inventory, lint_manifest
from agentoversight.manifest import Registry
from agentoversight.model import Severity

from .conftest import manifest


def codes(**patch: object) -> set[str]:
    return {f.code for f in lint_manifest(manifest(**patch))}


def test_base_manifest_is_clean() -> None:
    assert codes() == {"AO-M-REVERSIBILITY-UNDERSTATED", "AO-M-REVIEWER-NOT-INDEPENDENT"}


def test_boundary_gaps() -> None:
    got = codes(invokers=None, data=None, use_case__not_for=[], use_case__accountable="", tools=[])
    assert {
        "AO-M-NO-INVOKERS",
        "AO-M-NO-DATA",
        "AO-M-NO-NOT-FOR",
        "AO-M-NO-ACCOUNTABLE",
        "AO-M-NO-TOOLS",
    } <= got
    assert "AO-M-ESCALATION-UNKNOWN-TOOL" in got


def test_unbounded_tool_severity_follows_tier() -> None:
    tools = [{"name": "t", "review": "none"}]
    high = [f for f in lint_manifest(manifest(tools=tools, escalate=[])) if f.code == "AO-M-TOOL-UNBOUNDED"]
    assert high[0].severity is Severity.HIGH
    low = manifest(
        tools=tools,
        escalate=[],
        risk__decision="inform",
        risk__impact="low",
        risk__autonomy="in-the-loop",
        risk__reversibility="reversible",
        risk__data_sensitivity="internal",
        risk__declared_tier=4,
    )
    fs = {f.code: f for f in lint_manifest(low)}
    assert fs["AO-M-TOOL-UNBOUNDED"].severity is Severity.WARN
    assert "AO-M-AUTONOMY-MISMATCH" in fs


def test_tier_checks() -> None:
    assert "AO-M-TIER-UNDERSTATED" in codes(risk__declared_tier=2)
    assert "AO-M-TIER-UNDERSTATED" not in codes(risk__declared_tier=1)
    assert "AO-M-TIER-MISSING" in codes(risk__declared_tier=None)


def test_resilience_and_review_gaps() -> None:
    got = codes(resilience=None, suspend_on=[], oversight={"reviewers": []})
    assert {
        "AO-M-NO-KILL-SWITCH",
        "AO-M-NO-FALLBACK",
        "AO-M-NO-HALT-TARGET",
        "AO-M-NO-SUSPEND-RULES",
        "AO-M-NO-REVIEWERS",
    } <= got
    assert "AO-M-NO-RATE" in codes(
        tools=[{"name": "t", "review": "none", "limits": [{"field": "a", "op": "absent"}]}]
    )


def test_unknown_suspend_code() -> None:
    assert "AO-M-SUSPEND-UNKNOWN-CODE" in codes(suspend_on=[{"id": "s", "codes": ["AO-NOPE"]}])


def test_diff_flags_relaxed_controls_and_tier() -> None:
    v1 = manifest(
        risk__autonomy="in-the-loop", tools=[{"name": "pay", "review": "before", "rate_per_hour": 5}]
    )
    v2 = manifest(
        use_case__version="2",
        use_case__effective="2026-11-20T00:00:00Z",
        risk__autonomy="autonomous",
        risk__customer_facing=True,
        tools=[{"name": "pay", "review": "none"}, {"name": "refund", "review": "none"}],
        data={"sources": ["ledger", "crm"]},
        invokers={"principals": ["svc:sched", "user:clerk", "svc:new"]},
    )
    (f,) = diff_versions(Registry([v1, v2]))
    assert f.severity is Severity.WARN
    ev = f.evidence
    assert (
        ev["tools_added"] == ["refund"]
        and ev["data_added"] == ["crm"]
        and ev["invokers_added"] == ["svc:new"]
    )
    assert "pay: review before -> none" in ev["controls_relaxed"]  # type: ignore[operator]
    assert "pay: rate limit raised or removed" in ev["controls_relaxed"]  # type: ignore[operator]
    assert ev["tier"] == "2 -> 1"
    same = manifest(use_case__version="3", use_case__effective="2026-11-21T00:00:00Z")
    assert diff_versions(Registry([manifest(), same])) == []


def test_inventory_concentration() -> None:
    a = manifest()
    b = manifest(use_case__id="b", use_case__provider="p1")
    c = manifest(
        use_case__id="c",
        use_case__provider="p1",
        use_case__credentials=["cred-uc"],
        risk__decision="inform",
        risk__impact="low",
        risk__autonomy="in-the-loop",
        risk__reversibility="reversible",
        risk__data_sensitivity="internal",
        tools=[],
    )
    fs = inventory(Registry([a, b, c]))
    by = {f.code: f for f in fs}
    assert by["AO-INV-SHARED-CREDENTIAL"].severity is Severity.HIGH
    assert by["AO-INV-SHARED-CREDENTIAL"].evidence["use_cases"] == ["b", "c", "uc"]
    assert by["AO-INV-SHARED-PROVIDER"].evidence["use_cases"] == ["b", "c"]
    assert by["AO-INV-SHARED-DATA"].severity is Severity.INFO
