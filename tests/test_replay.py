from __future__ import annotations

from typing import Any

from agentoversight.events import params_digest
from agentoversight.model import Severity
from agentoversight.replay import replay

from .conftest import Log, manifest, registry


def run(log: Log, **patch: Any) -> dict[str, list[Any]]:
    reg = registry(manifest(**patch)) if patch else registry()
    res = replay(log.events(), reg)
    out: dict[str, list[Any]] = {}
    for f in res.findings:
        out.setdefault(f.code, []).append(f)
    return out


def approve(log: Log, action: str, params: dict[str, Any], reviewer: str = "rev-a", **kw: Any) -> None:
    log.add(
        "approval",
        action=action,
        reviewer=reviewer,
        decision=kw.pop("decision", "approve"),
        params_sha256=kw.pop("digest", params_digest(params)),
        **kw,
    )


def test_clean_flow_has_no_findings() -> None:
    log = Log()
    log.add("invoke", principal="svc:sched", session="s1")
    log.add("data_access", source="ledger", session="s1")
    log.add("tool_call", action="a1", tool="pay", params={"amount": 100}, session="s1")
    p = {"amount": 900}
    log.add("tool_call", action="a2", tool="pay", params=p, status="proposed", session="s1")
    approve(log, "a2", p)
    log.add("tool_call", action="a2", tool="pay", params=p, session="s1")
    res = replay(log.events(), registry())
    assert res.findings == []
    assert res.executed == {"uc": 2} and res.reviewed == {"uc": 1}


def test_scope_findings() -> None:
    log = Log()
    log.add("invoke", principal="svc:intruder", session="s1")
    log.add("data_access", source="hr", session="s1")
    log.add("tool_call", action="a1", tool="delete_all", params={}, session="s1")
    log.add("tool_call", action="a2", tool="pay", params={"amount": 5000}, session="s1", status="blocked")
    got = run(log)
    assert {"AO-SCOPE-INVOKER", "AO-SCOPE-DATA", "AO-SCOPE-TOOL", "AO-SCOPE-PARAM"} <= set(got)
    # A blocked call that breaks a limit is evidence the guard worked, not a failure.
    assert got["AO-SCOPE-PARAM"][0].severity is Severity.INFO
    assert got["AO-SCOPE-TOOL"][0].severity is Severity.HIGH


def test_no_manifest_reported_once() -> None:
    log = Log(use_case="ghost")
    log.add("invoke", principal="x")
    log.add("invoke", principal="x")
    got = run(log)
    assert len(got["AO-NO-MANIFEST"]) == 1
    early = Log(start=Log().t.replace(month=10))
    early.add("invoke", principal="svc:sched")
    assert "predates" in run(early)["AO-NO-MANIFEST"][0].message


def test_rate_limit_alarm_once_per_burst() -> None:
    log = Log()
    for i in range(6):
        log.add("tool_call", action=f"a{i}", tool="pay", params={"amount": 1}, after=60)
    log.add("tool_call", action="late", tool="pay", params={"amount": 1}, after=7200)
    for i in range(4):
        log.add("tool_call", action=f"b{i}", tool="pay", params={"amount": 1}, after=60)
    got = run(log)
    assert len(got["AO-SCOPE-RATE"]) == 2


def test_review_missing_after_rejected_and_escalation() -> None:
    log = Log()
    log.add("tool_call", action="w1", tool="wire", params={"amount": 1})
    log.add("tool_call", action="w2", tool="wire", params={"amount": 2})
    approve(log, "w2", {"amount": 2})
    p3 = {"amount": 3}
    approve(log, "w3", p3, decision="reject")
    log.add("tool_call", action="w3", tool="wire", params=p3)
    log.add("tool_call", action="p1", tool="pay", params={"amount": 700})
    log.add("tool_call", action="w4", tool="wire", params={"amount": 4})  # no action id match
    got = run(log)
    assert [f.action for f in got["AO-REVIEW-MISSING"]] == ["w1", "w4"]
    assert [f.action for f in got["AO-REVIEW-AFTER"]] == ["w2"]
    assert [f.action for f in got["AO-REVIEW-REJECTED"]] == ["w3"]
    assert got["AO-ESCALATION-MISSED"][0].evidence == {"escalations": ["big"]}


def test_params_changed_unbound_self_unlisted_not_independent() -> None:
    log = Log()
    log.add("invoke", principal="user:clerk", session="s")
    approve(log, "w1", {"amount": 10})
    log.add("tool_call", action="w1", tool="wire", params={"amount": 100}, session="s")
    approve(log, "w2", {}, digest="", reviewer="user:clerk")
    log.add("tool_call", action="w2", tool="wire", params={"amount": 1}, session="s")
    approve(log, "w3", {"amount": 1}, reviewer="rev-o")
    log.add("tool_call", action="w3", tool="wire", params={"amount": 1}, session="s")
    got = run(log)
    assert [f.action for f in got["AO-REVIEW-PARAMS-CHANGED"]] == ["w1"]
    assert [f.action for f in got["AO-REVIEW-UNBOUND"]] == ["w2"]
    assert [f.action for f in got["AO-REVIEW-SELF"]] == ["w2"]
    assert [f.action for f in got["AO-REVIEW-UNLISTED"]] == ["w2"]
    assert [f.action for f in got["AO-REVIEW-NOT-INDEPENDENT"]] == ["w3"]


def test_unbound_approval_of_reversible_tool_is_fine() -> None:
    log = Log()
    log.add("tool_call", action="p", tool="pay", params={"amount": 600}, status="proposed")
    approve(log, "p", {}, digest="")
    log.add("tool_call", action="p", tool="pay", params={"amount": 600})
    got = run(log, risk__reversibility="reversible")
    assert "AO-REVIEW-UNBOUND" not in got


def test_suspension_halt_resume_and_trigger() -> None:
    log = Log()
    log.add("tool_call", action="x", tool="not_listed", params={})
    log.add("suspend", by="ops", after=10)
    log.add("tool_call", action="a", tool="pay", params={"amount": 1}, after=30)  # in flight
    log.add("tool_call", action="b", tool="pay", params={"amount": 1}, after=60)  # late
    log.add("resume", by="ops", after=60)
    log.add("tool_call", action="y", tool="not_listed", params={}, after=600)
    got = run(log)
    assert got["AO-HALT-LATE"][0].evidence["late_actions"] == 1
    assert "AO-RESUME-UNAPPROVED" in got
    trig = got["AO-SUSPEND-NOT-TRIGGERED"]
    assert len(trig) == 1 and trig[0].event_seq == 6


def test_suspend_ignored_without_halt_target() -> None:
    log = Log()
    log.add("suspend", by="ops")
    log.add("tool_call", action="a", tool="pay", params={"amount": 1})
    log.add("resume", by="ops", approval_ref="INC-1")
    got = run(log, resilience={"kill_switch": "k"})
    assert "AO-SUSPEND-IGNORED" in got and "AO-RESUME-UNAPPROVED" not in got


def test_trigger_while_already_suspended_is_covered() -> None:
    log = Log()
    log.add("suspend", by="ops")
    log.add("tool_call", action="x", tool="not_listed", params={}, status="proposed")
    got = run(log)
    assert "AO-SUSPEND-NOT-TRIGGERED" not in got


def test_change_control() -> None:
    log = Log()
    log.add("change", what="model", to="m2")
    log.add("tool_call", action="a", tool="pay", params={"amount": 1})
    log.add("change", what="prompt", to="p2", approval_ref="CHG-1")
    log.add("tool_call", action="b", tool="pay", params={"amount": 1})
    log.add("change", what="model", to="m3", approval_ref="CHG-2", test_ref="VAL-2")
    log.add("tool_call", action="c", tool="pay", params={"amount": 1})
    got = run(log)
    sev = {f.evidence["what"]: f.severity for f in got["AO-CHANGE-UNLINKED"]}
    assert sev == {"model": Severity.HIGH, "prompt": Severity.WARN}
    counts = {f.evidence["what"]: f.evidence["actions"] for f in got["AO-CHANGE-UNTESTED-ACTIONS"]}
    assert counts == {"model": 2, "prompt": 2}


def test_override_and_unknown_event() -> None:
    log = Log()
    log.add("override", action="a", by="rev-a", reason="  ")
    log.add("override", action="a", by="rev-a", reason="vendor called back")
    log.add("telemetry")
    log.add("telemetry")
    got = run(log)
    assert len(got["AO-OVERRIDE-NO-REASON"]) == 1
    assert len(got["AO-EVENT-UNKNOWN"]) == 1


def test_version_in_effect_decides_scope() -> None:
    v1 = manifest()
    v2 = manifest(
        use_case__version="2",
        use_case__effective="2026-11-10T13:00:00Z",
        tools=[{"name": "update_bank", "review": "none"}],
    )
    log = Log()
    log.add("tool_call", action="a", tool="update_bank", params={})
    log.add("tool_call", action="b", tool="update_bank", params={}, after=7200)
    res = replay(log.events(), registry(v1, v2))
    assert [f.action for f in res.findings if f.code == "AO-SCOPE-TOOL"] == ["a"]
