"""Purpose-and-permitted-use manifests.

One TOML file per use case and version. The fields follow the OCC framework's component 2.1: what
the system is for and not for, who or what may invoke it, the data and systems it may reach, the
actions it could take, and the circumstances that may require human review or suspension. Section 3.1's
risk factors sit next to them so the tier can be computed from the same file.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import TypeVar

from agentoversight.constraints import Condition, ConstraintError
from agentoversight.model import (
    Autonomy,
    DataSensitivity,
    Decision,
    Explainability,
    Impact,
    Provenance,
    Reversibility,
    Review,
)
from agentoversight.timeutil import TimeError, parse_ts

SCHEMA = "agentoversight/1"
E = TypeVar("E", bound=Enum)


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class Tool:
    name: str
    review: Review
    limits: tuple[Condition, ...]
    rate_per_hour: int | None
    reversibility: Reversibility | None


@dataclass(frozen=True)
class Escalation:
    id: str
    tool: str
    when: tuple[Condition, ...]


@dataclass(frozen=True)
class SuspendRule:
    id: str
    codes: tuple[str, ...]


@dataclass(frozen=True)
class Reviewer:
    id: str
    team: str


@dataclass(frozen=True)
class Oversight:
    reviewers: tuple[Reviewer, ...]
    independent: bool
    min_seconds_per_item: float
    chars_per_second: float
    max_items_per_hour: int | None
    bulk_window_seconds: float
    bulk_count: int


@dataclass(frozen=True)
class Risk:
    decision: Decision
    reversibility: Reversibility
    impact: Impact
    autonomy: Autonomy
    data_sensitivity: DataSensitivity
    explainability: Explainability
    customer_facing: bool
    declared_tier: int | None


@dataclass(frozen=True)
class Manifest:
    id: str
    version: str
    effective: datetime
    owner_team: str
    accountable: str
    purpose: str
    not_for: tuple[str, ...]
    provenance: Provenance
    provider: str
    credentials: tuple[str, ...]
    risk: Risk
    invokers: tuple[str, ...]
    data_sources: tuple[str, ...]
    tools: tuple[Tool, ...]
    escalations: tuple[Escalation, ...]
    suspend_rules: tuple[SuspendRule, ...]
    oversight: Oversight
    kill_switch: str
    fallback: str
    halt_within_seconds: float | None
    source: str = ""

    def tool(self, name: str) -> Tool | None:
        for t in self.tools:
            if t.name == name:
                return t
        return None

    def reviewer(self, rid: str) -> Reviewer | None:
        for r in self.oversight.reviewers:
            if r.id == rid:
                return r
        return None


def _table(raw: dict[str, object], key: str, where: str, required: bool = True) -> dict[str, object]:
    val = raw.get(key)
    if val is None and not required:
        return {}
    if not isinstance(val, dict):
        raise ManifestError(f"{where}: [{key}] table is required")
    return val


def _str(raw: dict[str, object], key: str, where: str, default: str | None = None) -> str:
    val = raw.get(key, default)
    if not isinstance(val, str) or (default is None and not val.strip()):
        raise ManifestError(f"{where}: '{key}' must be a non-empty string")
    return val.strip()


def _strs(raw: dict[str, object], key: str, where: str) -> tuple[str, ...]:
    val = raw.get(key, [])
    if not isinstance(val, list) or not all(isinstance(v, str) and v.strip() for v in val):
        raise ManifestError(f"{where}: '{key}' must be a list of non-empty strings")
    return tuple(v.strip() for v in val)


def _enum(cls: type[E], raw: dict[str, object], key: str, where: str, default: E | None = None) -> E:
    val = raw.get(key)
    if val is None and default is not None:
        return default
    try:
        return cls(val)
    except ValueError as exc:
        allowed = ", ".join(str(m.value) for m in cls)
        raise ManifestError(f"{where}: '{key}' must be one of {allowed}") from exc


def _num(raw: dict[str, object], key: str, where: str, default: float | None) -> float | None:
    val = raw.get(key, default)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int | float) or val < 0:
        raise ManifestError(f"{where}: '{key}' must be a non-negative number")
    return float(val)


def _int(raw: dict[str, object], key: str, where: str, default: int | None) -> int | None:
    val = raw.get(key, default)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int) or val < 1:
        raise ManifestError(f"{where}: '{key}' must be a positive integer")
    return val


def _list(raw: dict[str, object], key: str, where: str) -> list[object]:
    val = raw.get(key, [])
    if not isinstance(val, list):
        raise ManifestError(f"{where}: '{key}' must be an array of tables")
    return val


def _conditions(raw: object, where: str) -> tuple[Condition, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise ManifestError(f"{where}: expected an array of tables")
    try:
        return tuple(Condition.parse(c, f"{where}[{i}]") for i, c in enumerate(raw))
    except ConstraintError as exc:
        raise ManifestError(str(exc)) from exc


def parse_manifest(raw: dict[str, object], source: str = "") -> Manifest:
    where = source or "manifest"
    if raw.get("schema") != SCHEMA:
        raise ManifestError(f"{where}: 'schema' must be {SCHEMA!r}")
    uc = _table(raw, "use_case", where)
    try:
        effective = parse_ts(uc.get("effective"), f"{where}: use_case.effective")
    except TimeError as exc:
        raise ManifestError(str(exc)) from exc
    risk_raw = _table(raw, "risk", where)
    tier = risk_raw.get("declared_tier")
    if tier is not None and (isinstance(tier, bool) or tier not in (1, 2, 3, 4)):
        raise ManifestError(f"{where}: risk.declared_tier must be 1, 2, 3 or 4")
    cf = risk_raw.get("customer_facing", False)
    if not isinstance(cf, bool):
        raise ManifestError(f"{where}: risk.customer_facing must be true or false")
    risk = Risk(
        decision=_enum(Decision, risk_raw, "decision", f"{where}: risk"),
        reversibility=_enum(Reversibility, risk_raw, "reversibility", f"{where}: risk"),
        impact=_enum(Impact, risk_raw, "impact", f"{where}: risk"),
        autonomy=_enum(Autonomy, risk_raw, "autonomy", f"{where}: risk"),
        data_sensitivity=_enum(DataSensitivity, risk_raw, "data_sensitivity", f"{where}: risk"),
        explainability=_enum(Explainability, risk_raw, "explainability", f"{where}: risk"),
        customer_facing=cf,
        declared_tier=tier if isinstance(tier, int) else None,
    )

    tools: list[Tool] = []
    tools_raw = raw.get("tools", [])
    if not isinstance(tools_raw, list):
        raise ManifestError(f"{where}: [[tools]] must be an array of tables")
    for i, t in enumerate(tools_raw):
        tw = f"{where}: tools[{i}]"
        if not isinstance(t, dict):
            raise ManifestError(f"{tw}: must be a table")
        rev = t.get("reversibility")
        tools.append(
            Tool(
                name=_str(t, "name", tw),
                review=_enum(Review, t, "review", tw),
                limits=_conditions(t.get("limits"), f"{tw}.limits"),
                rate_per_hour=_int(t, "rate_per_hour", tw, None),
                reversibility=None if rev is None else _enum(Reversibility, t, "reversibility", tw),
            )
        )
    names = [t.name for t in tools]
    if len(set(names)) != len(names):
        raise ManifestError(f"{where}: tool names must be unique")

    escalations: list[Escalation] = []
    for i, e in enumerate(_list(raw, "escalate", where)):
        ew = f"{where}: escalate[{i}]"
        if not isinstance(e, dict):
            raise ManifestError(f"{ew}: must be a table")
        when = _conditions(e.get("when"), f"{ew}.when")
        if not when:
            raise ManifestError(f"{ew}: 'when' needs at least one condition")
        escalations.append(Escalation(_str(e, "id", ew), _str(e, "tool", ew), when))

    suspend_rules: list[SuspendRule] = []
    for i, s in enumerate(_list(raw, "suspend_on", where)):
        sw = f"{where}: suspend_on[{i}]"
        if not isinstance(s, dict):
            raise ManifestError(f"{sw}: must be a table")
        codes = _strs(s, "codes", sw)
        if not codes:
            raise ManifestError(f"{sw}: 'codes' must name at least one finding code")
        suspend_rules.append(SuspendRule(_str(s, "id", sw), codes))

    ov = _table(raw, "oversight", where, required=False)
    reviewers: list[Reviewer] = []
    for i, r in enumerate(_list(ov, "reviewers", f"{where}: oversight")):
        rw = f"{where}: oversight.reviewers[{i}]"
        if not isinstance(r, dict):
            raise ManifestError(f"{rw}: must be a table with id and team")
        reviewers.append(Reviewer(_str(r, "id", rw), _str(r, "team", rw)))
    indep = ov.get("independent", False)
    if not isinstance(indep, bool):
        raise ManifestError(f"{where}: oversight.independent must be true or false")
    oversight = Oversight(
        reviewers=tuple(reviewers),
        independent=indep,
        min_seconds_per_item=_num(ov, "min_seconds_per_item", f"{where}: oversight", 10.0) or 0.0,
        chars_per_second=_num(ov, "chars_per_second", f"{where}: oversight", 25.0) or 25.0,
        max_items_per_hour=_int(ov, "max_items_per_hour", f"{where}: oversight", None),
        bulk_window_seconds=_num(ov, "bulk_window_seconds", f"{where}: oversight", 10.0) or 10.0,
        bulk_count=_int(ov, "bulk_count", f"{where}: oversight", 5) or 5,
    )
    res = _table(raw, "resilience", where, required=False)
    return Manifest(
        id=_str(uc, "id", f"{where}: use_case"),
        version=_str(uc, "version", f"{where}: use_case"),
        effective=effective,
        owner_team=_str(uc, "owner_team", f"{where}: use_case"),
        accountable=_str(uc, "accountable", f"{where}: use_case", ""),
        purpose=_str(uc, "purpose", f"{where}: use_case"),
        not_for=_strs(uc, "not_for", f"{where}: use_case"),
        provenance=_enum(Provenance, uc, "provenance", f"{where}: use_case"),
        provider=_str(uc, "provider", f"{where}: use_case", ""),
        credentials=_strs(uc, "credentials", f"{where}: use_case"),
        risk=risk,
        invokers=_strs(_table(raw, "invokers", where, required=False), "principals", f"{where}: invokers"),
        data_sources=_strs(_table(raw, "data", where, required=False), "sources", f"{where}: data"),
        tools=tuple(tools),
        escalations=tuple(escalations),
        suspend_rules=tuple(suspend_rules),
        oversight=oversight,
        kill_switch=_str(res, "kill_switch", f"{where}: resilience", ""),
        fallback=_str(res, "fallback", f"{where}: resilience", ""),
        halt_within_seconds=_num(res, "halt_within_seconds", f"{where}: resilience", None),
        source=source,
    )


def load_manifest(path: Path) -> Manifest:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ManifestError(f"{path}: {exc}") from exc
    return parse_manifest(raw, str(path))


def load_manifests(paths: Iterable[Path]) -> list[Manifest]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(p.glob("*.toml")))
        else:
            files.append(p)
    out = [load_manifest(f) for f in files]
    seen: set[tuple[str, str]] = set()
    for m in out:
        key = (m.id, m.version)
        if key in seen:
            raise ManifestError(f"{m.source}: duplicate use case {m.id} version {m.version}")
        seen.add(key)
    return out


class Registry:
    """Every version of every use case, looked up by the time of an event.

    The framework says a bank may document the boundary "before deployment and after a material
    change", so an event is judged against the version in effect when it happened, not the latest
    one.
    """

    def __init__(self, manifests: Iterable[Manifest]) -> None:
        self._by_id: dict[str, list[Manifest]] = {}
        for m in manifests:
            self._by_id.setdefault(m.id, []).append(m)
        for versions in self._by_id.values():
            versions.sort(key=lambda m: m.effective)

    def ids(self) -> list[str]:
        return sorted(self._by_id)

    def all(self) -> list[Manifest]:
        return [m for i in self.ids() for m in self._by_id[i]]

    def latest(self) -> list[Manifest]:
        return [self._by_id[i][-1] for i in self.ids()]

    def at(self, use_case: str, ts: datetime) -> Manifest | None:
        found: Manifest | None = None
        for m in self._by_id.get(use_case, []):
            if m.effective <= ts:
                found = m
            else:
                break
        return found

    def known(self, use_case: str) -> bool:
        return use_case in self._by_id
