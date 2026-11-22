from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest

from agentoversight.manifest import ManifestError, Registry, load_manifests, parse_manifest
from agentoversight.model import Autonomy, Review

from .conftest import T0, manifest, mraw

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "manifests"


def test_base_parses() -> None:
    m = manifest()
    assert m.id == "uc" and m.risk.autonomy is Autonomy.ON_THE_LOOP
    pay = m.tool("pay")
    assert pay is not None and pay.review is Review.NONE and pay.rate_per_hour == 3
    assert m.tool("nope") is None
    assert m.reviewer("rev-a") is not None and m.reviewer("x") is None


@pytest.mark.parametrize(
    "patch",
    [
        {"schema": "other/1"},
        {"use_case__effective": "2026-11-01T00:00:00"},
        {"use_case__id": ""},
        {"risk__autonomy": "sometimes"},
        {"risk__declared_tier": 5},
        {"risk__declared_tier": True},
        {"risk__customer_facing": "no"},
        {"tools": [{"name": "a", "review": "none"}, {"name": "a", "review": "none"}]},
        {"tools": [{"name": "a", "review": "maybe"}]},
        {"tools": [{"name": "a", "review": "none", "rate_per_hour": 0}]},
        {"escalate": [{"id": "e", "tool": "pay", "when": []}]},
        {"suspend_on": [{"id": "s", "codes": []}]},
        {"oversight": {"reviewers": ["rev-a"]}},
        {"oversight": {"independent": "yes"}},
        {"invokers": {"principals": "svc:sched"}},
        {"escalate": "x"},
    ],
)
def test_bad_manifests(patch: dict[str, object]) -> None:
    raw = mraw()
    for k, v in patch.items():
        sec, _, fld = k.partition("__")
        if fld:
            raw[sec][fld] = v
        else:
            raw[sec] = v
    with pytest.raises(ManifestError):
        parse_manifest(raw, "t")


def test_registry_picks_version_in_effect() -> None:
    v1 = manifest()
    v2 = manifest(use_case__version="2", use_case__effective="2026-11-10T12:00:00Z")
    reg = Registry([v2, v1])
    assert reg.at("uc", T0 - timedelta(seconds=1)) is v1
    assert reg.at("uc", T0) is v2
    assert reg.at("uc", T0.replace(month=10)) is None
    assert reg.at("other", T0) is None
    assert reg.known("uc") and not reg.known("other")
    assert [m.version for m in reg.all()] == ["1", "2"]
    assert reg.latest() == [v2]


def test_examples_load_and_duplicates_rejected(tmp_path: Path) -> None:
    ms = load_manifests([EXAMPLES])
    assert {m.id for m in ms} == {"ap-payment-agent", "credit-memo-drafter", "servicing-chat"}
    src = (EXAMPLES / "servicing-chat.toml").read_text()
    (tmp_path / "a.toml").write_text(src)
    (tmp_path / "b.toml").write_text(src)
    with pytest.raises(ManifestError, match="duplicate"):
        load_manifests([tmp_path])
    (tmp_path / "b.toml").write_text("not = [toml")
    with pytest.raises(ManifestError):
        load_manifests([tmp_path / "b.toml"])
