"""Plain-text and JSON rendering."""

from __future__ import annotations

import json
from collections import Counter

from agentoversight.manifest import Manifest
from agentoversight.model import Finding, Severity
from agentoversight.oversight import ReviewerStats
from agentoversight.tier import tier_for


def findings_text(findings: list[Finding]) -> str:
    if not findings:
        return "no findings\n"
    lines = []
    for f in findings:
        where = []
        if f.use_case:
            where.append(f.use_case)
        if f.event_seq is not None:
            where.append(f"seq {f.event_seq}")
        if f.action:
            where.append(f"action {f.action}")
        loc = f" [{', '.join(where)}]" if where else ""
        lines.append(f"{f.severity.label.upper():5} {f.code}{loc}: {f.message}")
    counts = Counter(f.severity for f in findings)
    lines.append(
        "total: "
        + ", ".join(f"{counts.get(s, 0)} {s.label}" for s in (Severity.HIGH, Severity.WARN, Severity.INFO))
    )
    return "\n".join(lines) + "\n"


def tier_text(manifests: list[Manifest]) -> str:
    lines = []
    for m in manifests:
        r = tier_for(m)
        declared = m.risk.declared_tier
        lines.append(
            f"{m.id} {m.version}: Tier {r.tier} ({r.name})"
            + (f", declared {declared}" if declared is not None else ", not declared")
        )
        for reason in r.reasons:
            lines.append(f"    {reason}")
        for b in r.blockers:
            lines.append(f"    {b}")
        if r.uncertainty:
            lines.append("    adds uncertainty: " + ", ".join(r.uncertainty))
    return "\n".join(lines) + "\n"


def tier_json(manifests: list[Manifest]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for m in manifests:
        r = tier_for(m)
        out.append(
            {
                "use_case": m.id,
                "version": m.version,
                "tier": r.tier,
                "tier_name": r.name,
                "declared_tier": m.risk.declared_tier,
                "reasons": list(r.reasons),
                "blockers": list(r.blockers),
                "uncertainty": list(r.uncertainty),
            }
        )
    return out


def reviewers_text(stats: list[ReviewerStats]) -> str:
    if not stats:
        return "no approval events\n"
    head = (
        f"{'reviewer':16} {'items':>6} {'rej':>4} {'mod':>4} {'short':>9} {'median_s':>9} "
        f"{'bursts':>6} {'peak/h':>6} {'cap/h':>6}"
    )
    lines = [head]
    for s in stats:
        short = f"{s.short}/{s.with_dwell}"
        lines.append(
            f"{s.reviewer[:16]:16} {s.items:>6} {s.rejected:>4} {s.modified:>4} {short:>9} "
            f"{'-' if s.median_dwell is None else s.median_dwell:>9} {s.bursts:>6} {s.max_per_hour:>6} "
            f"{'-' if s.capacity is None else s.capacity:>6}"
        )
    return "\n".join(lines) + "\n"


def dump_json(obj: object) -> str:
    return json.dumps(obj, indent=2, sort_keys=False, ensure_ascii=False) + "\n"
