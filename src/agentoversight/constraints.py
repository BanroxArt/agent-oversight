"""Testable conditions on tool-call parameters.

A purpose statement is only useful as a control if a machine can tell when an action falls outside
it. Each condition names a parameter (dotted path into the call's ``params``), an operator and a
value. The same type is used for permitted-use limits, escalation triggers and suspension triggers.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

OPS = ("<", "<=", ">", ">=", "==", "!=", "in", "not_in", "matches", "present", "absent")
_MISSING = object()


class ConstraintError(ValueError):
    pass


def _number(value: object) -> Decimal | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return Decimal(repr(value))
    if isinstance(value, str):
        try:
            d = Decimal(value.strip())
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    return None


def lookup(params: object, path: str) -> object:
    cur: object = params
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


@dataclass(frozen=True)
class Condition:
    field: str
    op: str
    value: object = None

    @classmethod
    def parse(cls, raw: object, where: str) -> Condition:
        if not isinstance(raw, dict):
            raise ConstraintError(f"{where}: condition must be a table")
        fld = raw.get("field")
        op = raw.get("op")
        if not isinstance(fld, str) or not fld or any(not p for p in fld.split(".")):
            raise ConstraintError(f"{where}: 'field' must be a dotted parameter path")
        if op not in OPS:
            raise ConstraintError(f"{where}: 'op' must be one of {', '.join(OPS)}")
        value = raw.get("value")
        if op in ("<", "<=", ">", ">=") and _number(value) is None:
            raise ConstraintError(f"{where}: {op} needs a finite number")
        if op in ("in", "not_in") and not isinstance(value, list):
            raise ConstraintError(f"{where}: {op} needs a list")
        if op == "matches":
            if not isinstance(value, str):
                raise ConstraintError(f"{where}: matches needs a regular expression string")
            try:
                re.compile(value)
            except re.error as exc:
                raise ConstraintError(f"{where}: bad regular expression: {exc}") from exc
        if op in ("present", "absent") and value is not None:
            raise ConstraintError(f"{where}: {op} takes no value")
        return cls(fld, op, value)

    def holds(self, params: object) -> bool:
        """True when the call's parameters satisfy the condition.

        A missing field never satisfies a comparison; it satisfies only ``absent``. A value of the
        wrong type never satisfies a numeric comparison. Both choices make a malformed call fail a
        permitted-use limit instead of slipping through it.
        """
        got = lookup(params, self.field)
        if self.op == "present":
            return got is not _MISSING
        if self.op == "absent":
            return got is _MISSING
        if got is _MISSING:
            return False
        if self.op in ("<", "<=", ">", ">="):
            a = _number(got)
            b = _number(self.value)
            if a is None or b is None:
                return False
            if self.op == "<":
                return a < b
            if self.op == "<=":
                return a <= b
            if self.op == ">":
                return a > b
            return a >= b
        if self.op == "==":
            return _equal(got, self.value)
        if self.op == "!=":
            return not _equal(got, self.value)
        if self.op == "in":
            assert isinstance(self.value, list)
            return any(_equal(got, v) for v in self.value)
        if self.op == "not_in":
            assert isinstance(self.value, list)
            return not any(_equal(got, v) for v in self.value)
        assert self.op == "matches" and isinstance(self.value, str)
        return isinstance(got, str) and re.fullmatch(self.value, got) is not None

    def describe(self) -> str:
        if self.op in ("present", "absent"):
            return f"{self.field} {self.op}"
        return f"{self.field} {self.op} {self.value!r}"


def _equal(a: object, b: object) -> bool:
    na, nb = _number(a), _number(b)
    if na is not None and nb is not None and not isinstance(a, str) and not isinstance(b, str):
        return na == nb
    return type(a) is type(b) and a == b


def all_hold(conditions: tuple[Condition, ...], params: object) -> bool:
    return all(c.holds(params) for c in conditions)


def first_failing(conditions: tuple[Condition, ...], params: object) -> Condition | None:
    for c in conditions:
        if not c.holds(params):
            return c
    return None
