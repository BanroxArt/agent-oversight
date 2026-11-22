from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
from typing import Any

from agentoversight.events import Event, parse_event, stamp
from agentoversight.manifest import Manifest, Registry, parse_manifest

T0 = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)

BASE: dict[str, Any] = {
    "schema": "agentoversight/1",
    "use_case": {
        "id": "uc",
        "version": "1",
        "effective": "2026-11-01T00:00:00Z",
        "owner_team": "ops",
        "accountable": "role:owner",
        "purpose": "Pay approved invoices.",
        "not_for": ["vendor changes"],
        "provenance": "in-house",
        "credentials": ["cred-uc"],
    },
    "risk": {
        "decision": "action",
        "reversibility": "hard",
        "impact": "high",
        "autonomy": "on-the-loop",
        "data_sensitivity": "confidential",
        "explainability": "traceable",
        "customer_facing": False,
        "declared_tier": 1,
    },
    "invokers": {"principals": ["svc:sched", "user:clerk"]},
    "data": {"sources": ["ledger"]},
    "tools": [
        {
            "name": "pay",
            "review": "none",
            "rate_per_hour": 3,
            "limits": [{"field": "amount", "op": "<=", "value": 1000}],
        },
        {"name": "wire", "review": "before", "reversibility": "irreversible"},
    ],
    "escalate": [{"id": "big", "tool": "pay", "when": [{"field": "amount", "op": ">", "value": 500}]}],
    "suspend_on": [{"id": "s", "codes": ["AO-SCOPE-TOOL"]}],
    "oversight": {
        "independent": True,
        "reviewers": [{"id": "rev-a", "team": "control"}, {"id": "rev-o", "team": "ops"}],
        "min_seconds_per_item": 10,
        "max_items_per_hour": 30,
        "bulk_window_seconds": 10,
        "bulk_count": 4,
    },
    "resilience": {"kill_switch": "revoke token", "fallback": "manual", "halt_within_seconds": 60},
}


def mraw(**patch: Any) -> dict[str, Any]:
    raw = copy.deepcopy(BASE)
    for key, val in patch.items():
        section, _, field = key.partition("__")
        if field:
            raw[section][field] = val
        elif val is None:
            raw.pop(section, None)
        else:
            raw[section] = val
    return raw


def manifest(**patch: Any) -> Manifest:
    return parse_manifest(mraw(**patch), "test")


def registry(*ms: Manifest) -> Registry:
    return Registry(ms or (manifest(),))


class Log:
    """Builds a small event log with increasing seq and timestamps."""

    def __init__(self, use_case: str = "uc", start: datetime = T0) -> None:
        self.raws: list[dict[str, Any]] = []
        self.t = start
        self.uc = use_case

    def add(self, etype: str, after: float = 1.0, **kw: Any) -> dict[str, Any]:
        self.t += timedelta(seconds=after)
        ev: dict[str, Any] = {
            "seq": len(self.raws) + 1,
            "ts": self.t.strftime("%Y-%m-%dT%H:%M:%S.%fZ").replace(".000000Z", "Z"),
            "type": etype,
            "use_case": kw.pop("use_case", self.uc),
        }
        ev.update(kw)
        self.raws.append(ev)
        return ev

    def events(self, chained: bool = False) -> list[Event]:
        raws = stamp(self.raws) if chained else self.raws
        return [parse_event(r, f"ev{i}") for i, r in enumerate(raws)]
