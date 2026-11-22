"""Manifest checks, inventory concentration and version diffs.

These are engineering defaults chosen for this tool, not requirements taken from the framework.
Each one names the framework component it gives evidence for (see ``codes.py``).
"""

from __future__ import annotations

import itertools
from collections import defaultdict

from agentoversight.codes import CODES
from agentoversight.manifest import Manifest, Registry
from agentoversight.model import Autonomy, Decision, Finding, Review, Severity
from agentoversight.tier import _REV_ORDER, tier_for


def lint_manifest(m: Manifest) -> list[Finding]:
    out: list[Finding] = []
    res = tier_for(m)
    tier = res.tier
    high_tier = tier <= 2

    def add(code: str, sev: Severity, msg: str, **ev: object) -> None:
        out.append(Finding(code, sev, msg, use_case=f"{m.id} v{m.version}", evidence=dict(ev)))

    if not m.invokers:
        add("AO-M-NO-INVOKERS", Severity.HIGH, "no [invokers] principals; any caller would look authorized")
    if not m.data_sources:
        add("AO-M-NO-DATA", Severity.WARN, "no [data] sources; every data access will be out of scope")
    if not m.not_for:
        add("AO-M-NO-NOT-FOR", Severity.WARN, "use_case.not_for is empty; say what the system must not do")
    if m.risk.decision is Decision.ACTION and not m.tools:
        add("AO-M-NO-TOOLS", Severity.HIGH, "decision is 'action' but no [[tools]] are listed")
    if not m.accountable:
        add("AO-M-NO-ACCOUNTABLE", Severity.WARN, "use_case.accountable is empty")

    for t in m.tools:
        if t.review is Review.NONE and not t.limits:
            add(
                "AO-M-TOOL-UNBOUNDED",
                Severity.HIGH if high_tier else Severity.WARN,
                f"tool {t.name!r} runs without review and without parameter limits",
                tool=t.name,
            )
        if t.review is Review.NONE and high_tier and t.rate_per_hour is None:
            add("AO-M-NO-RATE", Severity.WARN, f"tool {t.name!r} has no rate_per_hour", tool=t.name)
        if t.reversibility is not None and _REV_ORDER.index(t.reversibility) > _REV_ORDER.index(
            m.risk.reversibility
        ):
            add(
                "AO-M-REVERSIBILITY-UNDERSTATED",
                Severity.WARN,
                f"tool {t.name!r} is {t.reversibility.value}; use case says {m.risk.reversibility.value}",
                tool=t.name,
            )

    if m.risk.declared_tier is None:
        add("AO-M-TIER-MISSING", Severity.INFO, f"computed tier is {tier} ({res.name})", computed=tier)
    elif m.risk.declared_tier > tier:
        add(
            "AO-M-TIER-UNDERSTATED",
            Severity.HIGH,
            f"declared Tier {m.risk.declared_tier}, factors give Tier {tier} ({res.name})",
            declared=m.risk.declared_tier,
            computed=tier,
            reasons=list(res.reasons),
        )

    if m.risk.autonomy is Autonomy.IN_THE_LOOP:
        unreviewed = [t.name for t in m.tools if t.review is Review.NONE]
        if unreviewed:
            add(
                "AO-M-AUTONOMY-MISMATCH",
                Severity.HIGH,
                "autonomy is in-the-loop but these tools run without prior review: " + ", ".join(unreviewed),
                tools=unreviewed,
            )
    needs_review = any(t.review is Review.BEFORE for t in m.tools) or bool(m.escalations)
    if needs_review and not m.oversight.reviewers:
        add("AO-M-NO-REVIEWERS", Severity.HIGH, "review is required but [[oversight.reviewers]] is empty")
    if m.oversight.independent:
        same = [r.id for r in m.oversight.reviewers if r.team == m.owner_team]
        if same:
            add(
                "AO-M-REVIEWER-NOT-INDEPENDENT",
                Severity.WARN,
                f"independent review declared, but in {m.owner_team!r}: " + ", ".join(same),
                reviewers=same,
            )

    if high_tier:
        if not m.kill_switch:
            add("AO-M-NO-KILL-SWITCH", Severity.HIGH, f"Tier {tier} with no resilience.kill_switch")
        if not m.fallback:
            add("AO-M-NO-FALLBACK", Severity.WARN, f"Tier {tier} with no resilience.fallback")
        if m.halt_within_seconds is None:
            add("AO-M-NO-HALT-TARGET", Severity.WARN, f"Tier {tier} with no resilience.halt_within_seconds")
        if not m.suspend_rules:
            add("AO-M-NO-SUSPEND-RULES", Severity.WARN, f"Tier {tier} with no [[suspend_on]] rules")

    tool_names = {t.name for t in m.tools}
    for e in m.escalations:
        if e.tool not in tool_names:
            add(
                "AO-M-ESCALATION-UNKNOWN-TOOL",
                Severity.HIGH,
                f"escalation {e.id!r} names tool {e.tool!r}, which is not listed",
                escalation=e.id,
            )
    for s in m.suspend_rules:
        unknown = [c for c in s.codes if c not in CODES]
        if unknown:
            add(
                "AO-M-SUSPEND-UNKNOWN-CODE",
                Severity.WARN,
                f"suspension rule {s.id!r} names codes this tool never emits: " + ", ".join(unknown),
                rule=s.id,
                codes=unknown,
            )
    return out


def inventory(reg: Registry) -> list[Finding]:
    """Shared credentials, providers and data across use cases (framework 2.2, aggregate exposure)."""
    latest = reg.latest()
    tiers = {m.id: tier_for(m).tier for m in latest}
    groups: dict[tuple[str, str], set[str]] = defaultdict(set)
    for m in latest:
        for c in m.credentials:
            groups[("credential", c)].add(m.id)
        if m.provider:
            groups[("provider", m.provider)].add(m.id)
        for d in m.data_sources:
            groups[("data", d)].add(m.id)
    out: list[Finding] = []
    for (kind, name), ids in sorted(groups.items()):
        if len(ids) < 2:
            continue
        top = min(tiers[i] for i in ids)
        members = sorted(ids)
        if kind == "credential":
            out.append(
                Finding(
                    "AO-INV-SHARED-CREDENTIAL",
                    Severity.HIGH if top <= 2 else Severity.WARN,
                    f"credential {name!r} is shared by {len(ids)} use cases; actions cannot be told apart "
                    "and one compromise reaches all of them",
                    evidence={"credential": name, "use_cases": members, "highest_tier": top},
                )
            )
        elif kind == "provider":
            out.append(
                Finding(
                    "AO-INV-SHARED-PROVIDER",
                    Severity.INFO,
                    f"provider {name!r} serves {len(ids)} use cases",
                    evidence={"provider": name, "use_cases": members, "highest_tier": top},
                )
            )
        else:
            out.append(
                Finding(
                    "AO-INV-SHARED-DATA",
                    Severity.INFO,
                    f"data source {name!r} is read by {len(ids)} use cases",
                    evidence={"source": name, "use_cases": members, "highest_tier": top},
                )
            )
    return out


def diff_versions(reg: Registry) -> list[Finding]:
    """What changed between consecutive versions; each one is a lifecycle gate for approval."""
    out: list[Finding] = []
    by_id: dict[str, list[Manifest]] = defaultdict(list)
    for m in reg.all():
        by_id[m.id].append(m)
    for uid, versions in sorted(by_id.items()):
        for old, new in itertools.pairwise(versions):
            changes: dict[str, object] = {}
            ot, nt = {t.name: t for t in old.tools}, {t.name: t for t in new.tools}
            if added := sorted(set(nt) - set(ot)):
                changes["tools_added"] = added
            if removed := sorted(set(ot) - set(nt)):
                changes["tools_removed"] = removed
            relaxed = []
            for name in sorted(set(ot) & set(nt)):
                a, b = ot[name], nt[name]
                if a.review is Review.BEFORE and b.review is Review.NONE:
                    relaxed.append(f"{name}: review before -> none")
                if set(a.limits) - set(b.limits):
                    relaxed.append(f"{name}: limits removed or changed")
                loosened = b.rate_per_hour is None or (
                    a.rate_per_hour is not None and b.rate_per_hour > a.rate_per_hour
                )
                if a.rate_per_hour is not None and loosened:
                    relaxed.append(f"{name}: rate limit raised or removed")
            if relaxed:
                changes["controls_relaxed"] = relaxed
            if added_src := sorted(set(new.data_sources) - set(old.data_sources)):
                changes["data_added"] = added_src
            if added_inv := sorted(set(new.invokers) - set(old.invokers)):
                changes["invokers_added"] = added_inv
            if old.risk.autonomy is not new.risk.autonomy:
                changes["autonomy"] = f"{old.risk.autonomy.value} -> {new.risk.autonomy.value}"
            if old.risk.customer_facing != new.risk.customer_facing:
                changes["customer_facing"] = f"{old.risk.customer_facing} -> {new.risk.customer_facing}"
            told, tnew = tier_for(old).tier, tier_for(new).tier
            if told != tnew:
                changes["tier"] = f"{told} -> {tnew}"
            if not changes:
                continue
            sev = Severity.WARN if ("controls_relaxed" in changes or tnew < told) else Severity.INFO
            out.append(
                Finding(
                    "AO-M-CHANGE",
                    sev,
                    f"{uid} {old.version} -> {new.version}: " + ", ".join(sorted(changes)),
                    use_case=uid,
                    evidence=changes,
                )
            )
    return out
