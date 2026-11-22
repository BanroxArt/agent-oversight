"""Is the human review real? Analytics over the approval events in the log.

Framework component 2.3: "Review triggers, evidence, and procedures may be defined so that approval
is more than a nominal click. High volumes or bulk approval could reduce review quality and
contribute to alert fatigue." And: "A bank may evaluate how many agents, accounts, processes,
alerts, or actions one person can credibly monitor and the time available to intervene."

Each approval event should carry ``reviewer``, ``ts`` (decided), ``opened`` (when the item was put
in front of the reviewer), ``decision`` (approve, modify or reject) and, if known,
``content_chars`` (how much there was to read). Nothing here says a reviewer did a bad job. The
output says where the log cannot show that review took place, and how sure that reading is.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from agentoversight.events import Event
from agentoversight.manifest import Manifest, Registry
from agentoversight.model import Finding, Severity
from agentoversight.stats import burst_mask, max_in_window, percentile, runs, wilson, zero_event_upper
from agentoversight.timeutil import TimeError, fmt_ts, parse_ts


@dataclass(frozen=True)
class OversightConfig:
    min_items: int = 20
    short_rate_floor: float = 0.10


@dataclass
class _Item:
    ts: datetime
    use_case: str
    decision: str
    dwell: float | None
    needed: float
    seq: int


@dataclass
class ReviewerStats:
    reviewer: str
    use_cases: list[str]
    items: int
    approved: int
    modified: int
    rejected: int
    with_dwell: int
    short: int
    short_ci: tuple[float, float]
    median_dwell: float | None
    p10_dwell: float | None
    burst_items: int
    bursts: int
    max_per_hour: int
    max_hour_start: str
    capacity: int | None
    reject_upper: float | None

    def as_dict(self) -> dict[str, object]:
        return {
            "reviewer": self.reviewer,
            "use_cases": self.use_cases,
            "items": self.items,
            "approved": self.approved,
            "modified": self.modified,
            "rejected": self.rejected,
            "items_with_dwell": self.with_dwell,
            "short_dwell": self.short,
            "short_dwell_rate_95ci": [round(self.short_ci[0], 4), round(self.short_ci[1], 4)],
            "median_dwell_seconds": self.median_dwell,
            "p10_dwell_seconds": self.p10_dwell,
            "items_in_bursts": self.burst_items,
            "bursts": self.bursts,
            "max_items_in_an_hour": self.max_per_hour,
            "busiest_hour_starts": self.max_hour_start,
            "capacity_per_hour": self.capacity,
            "reject_rate_upper_95": None if self.reject_upper is None else round(self.reject_upper, 4),
        }


def _needed(m: Manifest, ev: Event) -> float:
    chars = ev.raw.get("content_chars")
    read = 0.0
    if isinstance(chars, int) and not isinstance(chars, bool) and chars > 0:
        read = chars / m.oversight.chars_per_second
    return max(m.oversight.min_seconds_per_item, read)


def analyze(
    events: list[Event], reg: Registry, cfg: OversightConfig | None = None
) -> tuple[list[ReviewerStats], list[Finding]]:
    cfg = cfg or OversightConfig()
    items: dict[str, list[_Item]] = defaultdict(list)
    manifests: dict[tuple[str, str], Manifest] = {}
    for ev in events:
        if ev.type != "approval":
            continue
        m = reg.at(ev.use_case, ev.ts)
        if m is None:
            continue
        reviewer = ev.get_str("reviewer") or "(none)"
        manifests[(reviewer, ev.use_case)] = m
        dwell: float | None = None
        opened = ev.raw.get("opened")
        if opened is not None:
            try:
                o = parse_ts(opened, f"seq {ev.seq}: opened")
                dwell = max(0.0, (ev.ts - o).total_seconds())
            except TimeError:
                dwell = None
        items[reviewer].append(
            _Item(ev.ts, ev.use_case, ev.get_str("decision") or "approve", dwell, _needed(m, ev), ev.seq)
        )

    stats: list[ReviewerStats] = []
    findings: list[Finding] = []
    for reviewer in sorted(items):
        its = sorted(items[reviewer], key=lambda i: (i.ts, i.seq))
        ucs = sorted({i.use_case for i in its})
        n = len(its)
        approved = sum(1 for i in its if i.decision == "approve")
        modified = sum(1 for i in its if i.decision == "modify")
        rejected = sum(1 for i in its if i.decision == "reject")
        dwells = [i for i in its if i.dwell is not None]
        short = sum(1 for i in dwells if i.dwell is not None and i.dwell < i.needed)
        ci = wilson(short, len(dwells))
        dvals = [i.dwell for i in dwells if i.dwell is not None]
        median = round(percentile(dvals, 50), 3) if dvals else None
        p10 = round(percentile(dvals, 10), 3) if dvals else None

        burst_items = 0
        bursts = 0
        for uc in ucs:
            m = manifests[(reviewer, uc)]
            times = [i.ts.timestamp() for i in its if i.use_case == uc and i.decision != "reject"]
            mask = burst_mask(times, m.oversight.bulk_window_seconds, m.oversight.bulk_count)
            burst_items += sum(mask)
            bursts += len(runs(mask))

        all_times = [i.ts.timestamp() for i in its]
        peak, peak_i = max_in_window(all_times, 3600.0)
        caps = [
            manifests[(reviewer, uc)].oversight.max_items_per_hour
            for uc in ucs
            if manifests[(reviewer, uc)].oversight.max_items_per_hour is not None
        ]
        capacity = min(c for c in caps if c is not None) if caps else None
        reject_upper = zero_event_upper(n) if (rejected + modified) == 0 and n >= cfg.min_items else None

        st = ReviewerStats(
            reviewer,
            ucs,
            n,
            approved,
            modified,
            rejected,
            len(dwells),
            short,
            ci,
            median,
            p10,
            burst_items,
            bursts,
            peak,
            fmt_ts(its[peak_i].ts) if its else "",
            capacity,
            reject_upper,
        )
        stats.append(st)

        flagged = False
        if len(dwells) < n / 2:
            findings.append(
                Finding(
                    "OV-NO-DWELL-DATA",
                    Severity.WARN,
                    f"{reviewer}: {n - len(dwells)} of {n} decisions have no 'opened' time",
                    evidence={"reviewer": reviewer},
                )
            )
        if len(dwells) >= cfg.min_items and ci[0] > cfg.short_rate_floor:
            flagged = True
            findings.append(
                Finding(
                    "OV-DWELL-SHORT",
                    Severity.WARN,
                    f"{reviewer}: {short} of {len(dwells)} decisions came faster than the item could be read "
                    f"(95% interval {ci[0]:.0%} to {ci[1]:.0%}; median {median}s)",
                    evidence={"reviewer": reviewer, "short": short, "items": len(dwells)},
                )
            )
        if bursts:
            flagged = True
            findings.append(
                Finding(
                    "OV-BULK",
                    Severity.WARN,
                    f"{reviewer}: {burst_items} approvals fell in {bursts} burst(s)",
                    evidence={"reviewer": reviewer, "items": burst_items, "bursts": bursts},
                )
            )
        if capacity is not None and peak > capacity:
            flagged = True
            findings.append(
                Finding(
                    "OV-OVER-CAPACITY",
                    Severity.WARN,
                    f"{reviewer}: {peak} decisions in the hour from {st.max_hour_start}; "
                    f"capacity is {capacity} across {len(ucs)} use case(s)",
                    evidence={"reviewer": reviewer, "peak": peak, "capacity": capacity, "use_cases": ucs},
                )
            )
        if reject_upper is not None:
            findings.append(
                Finding(
                    "OV-NO-REJECTS",
                    Severity.WARN if flagged else Severity.INFO,
                    f"{reviewer}: approved all {n} items unchanged; a true rejection rate above "
                    f"{reject_upper:.1%} would very likely have shown at least one",
                    evidence={"reviewer": reviewer, "items": n, "upper_95": round(reject_upper, 4)},
                )
            )
    return stats, findings
