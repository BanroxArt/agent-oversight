from __future__ import annotations

import copy

import pytest

from agentoversight.events import params_digest
from agentoversight.reconstruct import PackError, build_pack, render_markdown, verify_pack
from agentoversight.replay import replay

from .conftest import Log, registry


def _log() -> Log:
    log = Log()
    log.add("change", what="model", to="m1", approval_ref="CHG-1", test_ref="VAL-1")
    log.add("invoke", principal="svc:sched", session="s1")
    log.add("data_access", source="ledger", session="s1")
    log.add("invoke", principal="svc:sched", session="other")
    p = {"amount": 10}
    log.add("tool_call", action="w1", tool="wire", params=p, status="proposed", session="s1")
    log.add("approval", action="w1", reviewer="rev-a", decision="approve", params_sha256=params_digest(p))
    log.add("tool_call", action="w1", tool="wire", params={"amount": 99}, session="s1")
    log.add("output", session="s1", chars=120, sha256="ab" * 32)
    log.add("override", action="w1", by="rev-a", reason="recalled | by phone")
    return log


def test_pack_contents_and_verification() -> None:
    log = _log()
    evs = log.events(chained=True)
    reg = registry()
    pack = build_pack(evs, reg, "w1", replay(evs, reg).findings)
    seqs = [e["seq"] for e in pack["events"]]
    assert seqs == [2, 3, 5, 6, 7, 9]  # session up to the call, plus later events on the action
    assert pack["configuration_in_effect"]["model"]["test_ref"] == "VAL-1"
    assert pack["manifest"]["version"] == "1"
    assert [f["code"] for f in pack["findings"]] == ["AO-REVIEW-PARAMS-CHANGED"]
    assert verify_pack(pack) == []
    md = render_markdown(pack)
    assert "AO-REVIEW-PARAMS-CHANGED" in md and "recalled \\| by phone" in md


def test_tampering_is_caught() -> None:
    evs = _log().events(chained=True)
    reg = registry()
    pack = build_pack(evs, reg, "w1", [])
    bad = copy.deepcopy(pack)
    bad["events"][4]["params"]["amount"] = 10
    problems = verify_pack(bad)
    assert "pack_sha256 does not match the pack content" in problems
    assert any("does not match its own hash" in p for p in problems)
    bad2 = copy.deepcopy(pack)
    bad2["schema"] = "x"
    bad2["events"] = "gone"
    assert len(verify_pack(bad2)) == 3


def test_unknown_action() -> None:
    evs = _log().events()
    with pytest.raises(PackError):
        build_pack(evs, registry(), "nope", [])
