from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agentoversight.constraints import Condition, ConstraintError, first_failing


def c(field: str, op: str, value: object = None) -> Condition:
    raw: dict[str, object] = {"field": field, "op": op}
    if value is not None:
        raw["value"] = value
    return Condition.parse(raw, "t")


def test_numeric_ops_and_decimal_exactness() -> None:
    assert c("a", "<=", 0.3).holds({"a": 0.1 + 0.2}) is False  # 0.30000000000000004
    assert c("a", "<=", "0.3").holds({"a": "0.3"}) is True
    assert c("a", ">", 10).holds({"a": 10.5})
    assert not c("a", ">", 10).holds({"a": "ten"})
    assert not c("a", "<", 5).holds({"a": True})


def test_missing_field_fails_every_comparison() -> None:
    for op, val in (("<", 1), ("<=", 1), (">", 1), (">=", 1), ("==", 1), ("in", [1]), ("matches", ".*")):
        assert c("a", op, val).holds({}) is False
    assert c("a", "absent").holds({}) is True
    assert c("a", "present").holds({"a": None}) is True


def test_dotted_paths() -> None:
    cond = c("payee.source", "==", "vendor_master")
    assert cond.holds({"payee": {"source": "vendor_master"}})
    assert not cond.holds({"payee": "vendor_master"})


def test_in_not_in_matches() -> None:
    assert c("r", "in", ["ach", "rtp"]).holds({"r": "ach"})
    assert c("r", "not_in", ["wire"]).holds({"r": "ach"})
    assert not c("r", "not_in", ["wire"]).holds({"r": "wire"})
    assert c("i", "matches", "INV-[0-9]{3}").holds({"i": "INV-123"})
    assert not c("i", "matches", "INV-[0-9]{3}").holds({"i": "INV-1234"})  # fullmatch
    assert not c("i", "matches", "INV").holds({"i": 5})


def test_equality_does_not_coerce_strings_to_numbers() -> None:
    assert c("a", "==", 1).holds({"a": 1.0})
    assert not c("a", "==", 1).holds({"a": "1"})
    assert not c("a", "==", True).holds({"a": 1})


@pytest.mark.parametrize(
    "raw",
    [
        {"field": "", "op": "=="},
        {"field": "a..b", "op": "=="},
        {"field": "a", "op": "~"},
        {"field": "a", "op": "<", "value": "x"},
        {"field": "a", "op": "<", "value": float("nan")},
        {"field": "a", "op": "in", "value": "ach"},
        {"field": "a", "op": "matches", "value": "("},
        {"field": "a", "op": "present", "value": 1},
        "not a table",
    ],
)
def test_bad_conditions_rejected(raw: object) -> None:
    with pytest.raises(ConstraintError):
        Condition.parse(raw, "t")


def test_first_failing_reports_the_limit() -> None:
    limits = (c("a", "<=", 10), c("b", "==", "x"))
    assert first_failing(limits, {"a": 5, "b": "x"}) is None
    bad = first_failing(limits, {"a": 5, "b": "y"})
    assert bad is not None and bad.describe() == "b == 'x'"


@given(st.integers(-(10**12), 10**12), st.integers(-(10**12), 10**12))
def test_integer_comparisons_match_python(a: int, b: int) -> None:
    for op, fn in (("<", a < b), ("<=", a <= b), (">", a > b), (">=", a >= b)):
        assert c("x", op, b).holds({"x": a}) is fn
        assert c("x", op, b).holds({"x": str(a)}) is fn


@given(st.decimals(allow_nan=False, allow_infinity=False, places=4), st.integers(-1000, 1000))
def test_string_decimals_compare_exactly(a: Decimal, b: int) -> None:
    assert c("x", "<=", b).holds({"x": str(a)}) is (a <= b)
