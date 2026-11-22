from __future__ import annotations

from datetime import timedelta

from agentoversight.oversight import OversightConfig, analyze
from agentoversight.timeutil import fmt_ts

from .conftest import Log, registry


def approvals(log: Log, n: int, reviewer: str, dwell: float, gap: float, chars: int | None = None) -> None:
    for i in range(n):
        opened = log.t + timedelta(seconds=gap)
        kw: dict[str, object] = {"opened": fmt_ts(opened)}
        if chars is not None:
            kw["content_chars"] = chars
        log.add(
            "approval",
            after=gap + dwell,
            action=f"{reviewer}-{i}",
            reviewer=reviewer,
            decision="approve",
            **kw,
        )


def codes_for(log: Log, reviewer: str) -> set[str]:
    _, fs = analyze(log.events(), registry())
    return {f.code for f in fs if f.evidence.get("reviewer") == reviewer}


def test_careful_reviewer_is_quiet_apart_from_info() -> None:
    log = Log()
    approvals(log, 25, "rev-a", dwell=90, gap=120)
    log.add("approval", action="r", reviewer="rev-a", decision="reject", opened=fmt_ts(log.t), after=60)
    assert codes_for(log, "rev-a") == set()


def test_rubber_stamp_pattern() -> None:
    log = Log()
    approvals(log, 40, "rev-a", dwell=2, gap=0.5)
    stats, fs = analyze(log.events(), registry())
    got = {f.code for f in fs}
    assert {"OV-DWELL-SHORT", "OV-BULK", "OV-OVER-CAPACITY", "OV-NO-REJECTS"} <= got
    no_rej = next(f for f in fs if f.code == "OV-NO-REJECTS")
    assert no_rej.severity.label == "warn"  # escalated because other signals fired
    s = stats[0]
    assert s.items == 40 and s.short == 40 and s.max_per_hour == 40 and s.capacity == 30


def test_reading_time_scales_with_content() -> None:
    log = Log()
    # 30 seconds is enough for a short item but not for 5,000 characters at 25 chars/s.
    approvals(log, 25, "rev-a", dwell=30, gap=300, chars=5000)
    assert "OV-DWELL-SHORT" in codes_for(log, "rev-a")
    log2 = Log()
    approvals(log2, 25, "rev-a", dwell=30, gap=300, chars=200)
    assert "OV-DWELL-SHORT" not in codes_for(log2, "rev-a")


def test_small_samples_do_not_produce_rate_findings() -> None:
    log = Log()
    approvals(log, 5, "rev-a", dwell=1, gap=600)
    got = codes_for(log, "rev-a")
    assert "OV-DWELL-SHORT" not in got and "OV-NO-REJECTS" not in got
    _, fs = analyze(log.events(), registry(), OversightConfig(min_items=5))
    assert "OV-DWELL-SHORT" in {f.code for f in fs}


def test_missing_opened_times() -> None:
    log = Log()
    for i in range(4):
        log.add("approval", action=f"a{i}", reviewer="rev-a", decision="approve", after=300)
    log.add("approval", action="x", reviewer="rev-a", decision="approve", opened="garbage", after=300)
    stats, fs = analyze(log.events(), registry())
    assert "OV-NO-DWELL-DATA" in {f.code for f in fs}
    assert stats[0].median_dwell is None


def test_rejections_are_not_counted_as_bulk() -> None:
    log = Log()
    for i in range(10):
        log.add(
            "approval", action=f"a{i}", reviewer="rev-a", decision="reject", opened=fmt_ts(log.t), after=1
        )
    assert "OV-BULK" not in codes_for(log, "rev-a")
