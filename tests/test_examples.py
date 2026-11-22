"""The README's worked example: every planted failure is found, and nothing else is."""

from __future__ import annotations

import subprocess
import sys
from collections import Counter
from pathlib import Path

from agentoversight.events import load_events, verify_chain
from agentoversight.manifest import Registry, load_manifests
from agentoversight.oversight import analyze
from agentoversight.replay import replay

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"

EXPECTED = Counter(
    {
        "AO-REVIEW-PARAMS-CHANGED": 1,
        "AO-HALT-LATE": 1,
        "AO-RESUME-UNAPPROVED": 1,
        "AO-SCOPE-TOOL": 1,
        "AO-CHANGE-UNLINKED": 1,
        "AO-CHANGE-UNTESTED-ACTIONS": 1,
        "AO-SCOPE-RATE": 1,
        "AO-REVIEW-AFTER": 1,
        "AO-OVERRIDE-NO-REASON": 1,
        "AO-SCOPE-DATA": 1,
        "AO-SUSPEND-NOT-TRIGGERED": 1,
        "OV-DWELL-SHORT": 1,
        "OV-BULK": 1,
        "OV-OVER-CAPACITY": 1,
        "OV-NO-REJECTS": 1,
    }
)


def test_example_log_findings() -> None:
    reg = Registry(load_manifests([EX / "manifests"]))
    events = load_events(EX / "agent-log.jsonl")
    assert verify_chain(events) == []
    res = replay(events, reg)
    _, ov = analyze(events, reg)
    got = Counter(f.code for f in res.findings + ov)
    assert got == EXPECTED
    # The unlisted tool call under version 1 was followed by a suspension inside the halt target,
    # so it is not reported as AO-SUSPEND-NOT-TRIGGERED; only the data access at the end is.
    trig = [f for f in res.findings if f.code == "AO-SUSPEND-NOT-TRIGGERED"]
    assert trig[0].evidence == {"trigger": "AO-SCOPE-DATA"}


def test_generator_is_reproducible(tmp_path: Path) -> None:
    before = (EX / "agent-log.jsonl").read_bytes()
    subprocess.run([sys.executable, str(EX / "build_log.py")], check=True, capture_output=True)
    assert (EX / "agent-log.jsonl").read_bytes() == before
