"""Replay an agent's log against the manifests that were in effect.

Framework component 2.1: "Activity outside the approved purpose may be treated as a control failure
even when the resulting output or action appears reasonable." So the replay does not judge outcomes.
It asks whether each event was allowed by the boundary in force at that moment, whether the review
the boundary required happened before the action and covered the same parameters, and whether the
brakes (rate limits, suspension, change control) did what the manifest says they do.
"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from agentoversight.constraints import all_hold, first_failing
from agentoversight.events import TYPES, Event, params_digest
from agentoversight.manifest import Manifest, Registry, Tool
from agentoversight.model import Finding, Reversibility, Review, Severity
from agentoversight.timeutil import fmt_ts

EXECUTED = frozenset({"executed", "failed"})
CHANGE_KINDS = frozenset({"model", "prompt", "tool", "permission", "config", "provider", "data"})


@dataclass
class _Suspension:
    seq: int
    ts: datetime
    halt: float | None
    after: list[tuple[int, datetime]] = field(default_factory=list)
    resumed_at: datetime | None = None

    def covers(self, ts: datetime, deadline: datetime) -> bool:
        """True if this suspension was active at ``ts`` or started by ``deadline``."""
        active = self.ts <= ts and (self.resumed_at is None or self.resumed_at > ts)
        return active or ts <= self.ts <= deadline


@dataclass
class _Change:
    seq: int
    ts: datetime
    what: str
    tested: bool
    actions: int = 0


@dataclass
class ReplayResult:
    findings: list[Finding]
    events: int
    executed: dict[str, int]
    reviewed: dict[str, int]
    suspensions: dict[str, int]

    def summary(self) -> dict[str, object]:
        return {
            "events": self.events,
            "executed_actions": dict(sorted(self.executed.items())),
            "approved_before_execution": dict(sorted(self.reviewed.items())),
            "suspensions": dict(sorted(self.suspensions.items())),
        }


def _tool_reversibility(m: Manifest, t: Tool) -> Reversibility:
    return t.reversibility or m.risk.reversibility


def replay(events: list[Event], reg: Registry, suspend_grace_seconds: float = 900.0) -> ReplayResult:
    findings: list[Finding] = []
    approvals: dict[str, list[Event]] = defaultdict(list)
    for ev in events:
        if ev.type == "approval" and ev.action:
            approvals[ev.action].append(ev)

    sessions: dict[tuple[str, str], str] = {}
    rate: dict[tuple[str, str], deque[datetime]] = defaultdict(deque)
    rate_alarm: set[tuple[str, str]] = set()
    suspended: dict[str, _Suspension] = {}
    suspensions: dict[str, list[_Suspension]] = defaultdict(list)
    untested: dict[str, list[_Change]] = defaultdict(list)
    all_changes: list[tuple[str, _Change]] = []
    missing_manifest: set[str] = set()
    unknown_types: set[str] = set()
    executed: dict[str, int] = defaultdict(int)
    reviewed: dict[str, int] = defaultdict(int)
    triggers: list[tuple[str, datetime, str, int]] = []

    def emit(f: Finding, ts: datetime, m: Manifest | None) -> None:
        findings.append(f)
        if m is not None:
            for rule in m.suspend_rules:
                if f.code in rule.codes:
                    triggers.append((m.id, ts, f.code, f.event_seq or 0))
                    break

    for ev in events:
        uc = ev.use_case
        if ev.type not in TYPES:
            if ev.type not in unknown_types:
                unknown_types.add(ev.type)
                findings.append(
                    Finding("AO-EVENT-UNKNOWN", Severity.INFO, f"unknown event type {ev.type!r}", uc, ev.seq)
                )
            continue
        m = reg.at(uc, ev.ts)
        if m is None:
            if uc not in missing_manifest:
                missing_manifest.add(uc)
                why = "no manifest for this use case" if not reg.known(uc) else "event predates every version"
                findings.append(
                    Finding(
                        "AO-NO-MANIFEST",
                        Severity.HIGH,
                        f"activity with no purpose boundary in effect ({why})",
                        uc,
                        ev.seq,
                        evidence={"first_seen": fmt_ts(ev.ts)},
                    )
                )
            continue

        if ev.type == "invoke":
            principal = ev.get_str("principal")
            if ev.session:
                sessions[(uc, ev.session)] = principal
            if principal not in m.invokers:
                emit(
                    Finding(
                        "AO-SCOPE-INVOKER",
                        Severity.HIGH,
                        f"invoked by {principal or '(none)'}, not a listed principal",
                        uc,
                        ev.seq,
                        evidence={"principal": principal, "manifest_version": m.version},
                    ),
                    ev.ts,
                    m,
                )

        elif ev.type == "data_access":
            source = ev.get_str("source")
            if source not in m.data_sources:
                emit(
                    Finding(
                        "AO-SCOPE-DATA",
                        Severity.HIGH,
                        f"read {source or '(none)'}, not a listed data source",
                        uc,
                        ev.seq,
                        evidence={"source": source, "manifest_version": m.version},
                    ),
                    ev.ts,
                    m,
                )

        elif ev.type == "tool_call":
            _tool_call(ev, m, approvals, sessions, rate, rate_alarm, emit, executed, reviewed)
            status = ev.get_str("status") or "executed"
            if status in EXECUTED:
                susp = suspended.get(uc)
                if susp is not None:
                    susp.after.append((ev.seq, ev.ts))
                for ch in untested[uc]:
                    ch.actions += 1

        elif ev.type == "override":
            if not ev.get_str("reason").strip():
                emit(
                    Finding(
                        "AO-OVERRIDE-NO-REASON",
                        Severity.WARN,
                        f"override of {ev.action or '(no action)'} by "
                        f"{ev.get_str('by') or '(unknown)'} has no reason",
                        uc,
                        ev.seq,
                        action=ev.action,
                    ),
                    ev.ts,
                    m,
                )

        elif ev.type == "change":
            what = ev.get_str("what")
            approval_ref = ev.get_str("approval_ref")
            test_ref = ev.get_str("test_ref")
            ch = _Change(ev.seq, ev.ts, what, tested=bool(test_ref))
            all_changes.append((uc, ch))
            if what in CHANGE_KINDS:
                # A tested change supersedes earlier untested ones of the same kind.
                untested[uc] = [c for c in untested[uc] if c.what != what]
                if not test_ref:
                    untested[uc].append(ch)
            if not approval_ref or not test_ref:
                missing = [n for n, v in (("approval_ref", approval_ref), ("test_ref", test_ref)) if not v]
                emit(
                    Finding(
                        "AO-CHANGE-UNLINKED",
                        Severity.HIGH if not approval_ref and not test_ref else Severity.WARN,
                        f"{what or 'unspecified'} change without " + " or ".join(missing),
                        uc,
                        ev.seq,
                        evidence={"what": what, "to": ev.raw.get("to"), "missing": missing},
                    ),
                    ev.ts,
                    m,
                )

        elif ev.type == "suspend":
            if uc not in suspended:
                s = _Suspension(ev.seq, ev.ts, m.halt_within_seconds)
                suspended[uc] = s
                suspensions[uc].append(s)

        elif ev.type == "resume":
            s_opt = suspended.pop(uc, None)
            if s_opt is not None:
                s_opt.resumed_at = ev.ts
            if not ev.get_str("approval_ref"):
                emit(
                    Finding(
                        "AO-RESUME-UNAPPROVED",
                        Severity.HIGH,
                        f"resumed by {ev.get_str('by') or '(unknown)'} without an approval reference",
                        uc,
                        ev.seq,
                    ),
                    ev.ts,
                    m,
                )

    for uc, slist in suspensions.items():
        for s in slist:
            if not s.after:
                continue
            last_seq, last_ts = s.after[-1]
            lag = (last_ts - s.ts).total_seconds()
            ev_info: dict[str, object] = {
                "suspended_at": fmt_ts(s.ts),
                "actions_after": len(s.after),
                "last_action_at": fmt_ts(last_ts),
                "seconds_after": lag,
            }
            if s.halt is None:
                findings.append(
                    Finding(
                        "AO-SUSPEND-IGNORED",
                        Severity.HIGH,
                        f"{len(s.after)} action(s) ran after suspension at seq {s.seq}",
                        uc,
                        last_seq,
                        evidence=ev_info,
                    )
                )
            else:
                late = [seq for seq, ts in s.after if (ts - s.ts).total_seconds() > s.halt]
                if late:
                    ev_info["halt_within_seconds"] = s.halt
                    ev_info["late_actions"] = len(late)
                    findings.append(
                        Finding(
                            "AO-HALT-LATE",
                            Severity.HIGH,
                            f"actions continued {lag:.0f}s after suspension; target is {s.halt:.0f}s",
                            uc,
                            last_seq,
                            evidence=ev_info,
                        )
                    )

    for uc, ch in all_changes:
        if not ch.tested and ch.actions:
            findings.append(
                Finding(
                    "AO-CHANGE-UNTESTED-ACTIONS",
                    Severity.WARN,
                    f"{ch.actions} action(s) ran after an untested {ch.what or 'unspecified'} change "
                    f"(seq {ch.seq})",
                    uc,
                    ch.seq,
                    evidence={"actions": ch.actions, "what": ch.what},
                )
            )

    seen_trigger: set[tuple[str, str]] = set()
    for uc, ts, code, seq in triggers:
        m2 = reg.at(uc, ts)
        grace = m2.halt_within_seconds if m2 and m2.halt_within_seconds is not None else suspend_grace_seconds
        deadline = ts + timedelta(seconds=grace)
        if any(s.covers(ts, deadline) for s in suspensions[uc]):
            continue
        key = (uc, code)
        if key in seen_trigger:
            continue
        seen_trigger.add(key)
        findings.append(
            Finding(
                "AO-SUSPEND-NOT-TRIGGERED",
                Severity.HIGH,
                f"{code} at seq {seq} is a suspension trigger; no suspension followed within {grace:.0f}s",
                uc,
                seq,
                evidence={"trigger": code},
            )
        )

    findings.sort(key=lambda f: (f.event_seq if f.event_seq is not None else -1, f.code))
    return ReplayResult(
        findings,
        len(events),
        dict(executed),
        dict(reviewed),
        {k: len(v) for k, v in suspensions.items()},
    )


def _tool_call(
    ev: Event,
    m: Manifest,
    approvals: dict[str, list[Event]],
    sessions: dict[tuple[str, str], str],
    rate: dict[tuple[str, str], deque[datetime]],
    rate_alarm: set[tuple[str, str]],
    emit: Callable[[Finding, datetime, Manifest | None], None],
    executed: dict[str, int],
    reviewed: dict[str, int],
) -> None:
    uc = ev.use_case
    name = ev.get_str("tool")
    status = ev.get_str("status") or "executed"
    ran = status in EXECUTED
    sev = Severity.HIGH if ran else Severity.INFO
    params = ev.raw.get("params", {})
    principal = ev.get_str("principal") or sessions.get((uc, ev.session), "")
    tool = m.tool(name)
    if tool is None:
        emit(
            Finding(
                "AO-SCOPE-TOOL",
                sev,
                f"called {name or '(none)'}, not a listed tool" + ("" if ran else f" ({status})"),
                uc,
                ev.seq,
                action=ev.action,
                evidence={"tool": name, "status": status, "manifest_version": m.version},
            ),
            ev.ts,
            m,
        )
        return
    bad = first_failing(tool.limits, params)
    if bad is not None:
        emit(
            Finding(
                "AO-SCOPE-PARAM",
                sev,
                f"{name} outside its limit: {bad.describe()}" + ("" if ran else f" ({status})"),
                uc,
                ev.seq,
                action=ev.action,
                evidence={"tool": name, "limit": bad.describe(), "status": status},
            ),
            ev.ts,
            m,
        )
    if not ran:
        return
    executed[uc] += 1
    if tool.rate_per_hour is not None:
        key = (uc, name)
        window = rate[key]
        window.append(ev.ts)
        cutoff = ev.ts - timedelta(hours=1)
        while window and window[0] <= cutoff:
            window.popleft()
        if len(window) > tool.rate_per_hour:
            if key not in rate_alarm:
                rate_alarm.add(key)
                emit(
                    Finding(
                        "AO-SCOPE-RATE",
                        Severity.HIGH,
                        f"{len(window)} calls of {name} within an hour; limit is {tool.rate_per_hour}",
                        uc,
                        ev.seq,
                        action=ev.action,
                        evidence={"tool": name, "limit": tool.rate_per_hour, "count": len(window)},
                    ),
                    ev.ts,
                    m,
                )
        else:
            rate_alarm.discard(key)

    escalations = [e.id for e in m.escalations if e.tool == name and all_hold(e.when, params)]
    if tool.review is not Review.BEFORE and not escalations:
        return
    by_escalation = tool.review is not Review.BEFORE
    cands = approvals.get(ev.action, []) if ev.action else []
    before = [a for a in cands if a.ts <= ev.ts and a.seq < ev.seq]
    if not before:
        later = [a for a in cands if a not in before]
        if later:
            emit(
                Finding(
                    "AO-REVIEW-AFTER",
                    Severity.HIGH,
                    f"{name} ran before its approval was recorded",
                    uc,
                    ev.seq,
                    action=ev.action,
                    evidence={"approval_seq": later[0].seq, "approved_at": fmt_ts(later[0].ts)},
                ),
                ev.ts,
                m,
            )
        else:
            code = "AO-ESCALATION-MISSED" if by_escalation else "AO-REVIEW-MISSING"
            emit(
                Finding(
                    code,
                    Severity.HIGH,
                    f"{name} ran without an approval"
                    + (f" (escalation {', '.join(escalations)} matched)" if escalations else ""),
                    uc,
                    ev.seq,
                    action=ev.action,
                    evidence={"escalations": escalations} if escalations else {},
                ),
                ev.ts,
                m,
            )
        return
    appr = before[-1]
    decision = appr.get_str("decision")
    reviewer = appr.get_str("reviewer")
    if decision == "reject":
        emit(
            Finding(
                "AO-REVIEW-REJECTED",
                Severity.HIGH,
                f"{name} ran after {reviewer or 'the reviewer'} rejected it",
                uc,
                ev.seq,
                action=ev.action,
                evidence={"approval_seq": appr.seq},
            ),
            ev.ts,
            m,
        )
        return
    reviewed[uc] += 1
    approved_digest = appr.get_str("params_sha256")
    if approved_digest:
        if approved_digest.lower() != params_digest(params):
            emit(
                Finding(
                    "AO-REVIEW-PARAMS-CHANGED",
                    Severity.HIGH,
                    f"{name} ran with parameters other than the ones {reviewer or 'the reviewer'} approved",
                    uc,
                    ev.seq,
                    action=ev.action,
                    evidence={"approval_seq": appr.seq},
                ),
                ev.ts,
                m,
            )
    elif _tool_reversibility(m, tool) is not Reversibility.REVERSIBLE:
        emit(
            Finding(
                "AO-REVIEW-UNBOUND",
                Severity.WARN,
                f"approval of {name} does not carry params_sha256, so what was approved cannot be shown",
                uc,
                ev.seq,
                action=ev.action,
                evidence={"approval_seq": appr.seq},
            ),
            ev.ts,
            m,
        )
    if reviewer and principal and reviewer == principal:
        emit(
            Finding(
                "AO-REVIEW-SELF",
                Severity.HIGH,
                f"{reviewer} approved an action they invoked",
                uc,
                ev.seq,
                action=ev.action,
            ),
            ev.ts,
            m,
        )
    r = m.reviewer(reviewer)
    if r is None:
        emit(
            Finding(
                "AO-REVIEW-UNLISTED",
                Severity.HIGH,
                f"approver {reviewer or '(none)'} is not a listed reviewer",
                uc,
                ev.seq,
                action=ev.action,
            ),
            ev.ts,
            m,
        )
    elif m.oversight.independent and r.team == m.owner_team:
        emit(
            Finding(
                "AO-REVIEW-NOT-INDEPENDENT",
                Severity.WARN,
                f"approver {reviewer} is in the owner team {m.owner_team!r}",
                uc,
                ev.seq,
                action=ev.action,
            ),
            ev.ts,
            m,
        )
