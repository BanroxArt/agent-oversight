from __future__ import annotations

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agentoversight.stats import burst_mask, max_in_window, percentile, runs, wilson, zero_event_upper


@given(st.integers(1, 5000), st.data())
def test_wilson_contains_estimate_and_stays_in_unit_interval(n: int, data: st.DataObject) -> None:
    k = data.draw(st.integers(0, n))
    lo, hi = wilson(k, n)
    assert 0.0 <= lo <= k / n + 1e-12 and k / n - 1e-12 <= hi <= 1.0


def test_wilson_known_value_and_errors() -> None:
    lo, hi = wilson(56, 66)
    assert round(lo, 3) == 0.743 and round(hi, 3) == 0.916
    assert wilson(0, 0) == (0.0, 1.0)
    with pytest.raises(ValueError):
        wilson(3, 2)


@given(st.integers(1, 10000))
def test_zero_event_upper_is_exact_and_near_rule_of_three(n: int) -> None:
    u = zero_event_upper(n)
    assert math.isclose((1 - u) ** n, 0.05, rel_tol=1e-9)
    if n >= 30:
        assert abs(u - 3 / n) < 0.15 * 3 / n
    assert zero_event_upper(0) == 1.0


def brute_mask(times: list[float], window: float, count: int) -> list[bool]:
    out = []
    for t in times:
        hit = False
        for s in times:
            if s <= t <= s + window and sum(1 for u in times if s <= u <= s + window) >= count:
                hit = True
                break
        out.append(hit)
    return out


@given(
    st.lists(st.integers(0, 200), max_size=40).map(sorted),
    st.integers(0, 30),
    st.integers(1, 6),
)
def test_burst_mask_matches_brute_force(times: list[int], window: int, count: int) -> None:
    ts = [float(t) for t in times]
    assert burst_mask(ts, float(window), count) == brute_mask(ts, float(window), count)


@given(st.lists(st.integers(0, 10000), max_size=60).map(sorted), st.integers(1, 3600))
def test_max_in_window_matches_brute_force(times: list[int], window: int) -> None:
    ts = [float(t) for t in times]
    best, i = max_in_window(ts, float(window))
    brute = max((sum(1 for u in ts if s <= u < s + window) for s in ts), default=0)
    assert best == brute
    if ts:
        assert sum(1 for u in ts if ts[i] <= u < ts[i] + window) == best


def test_runs_and_percentile() -> None:
    assert runs([True, True, False, True]) == [(0, 1), (3, 3)]
    assert runs([]) == []
    assert percentile([1.0, 2.0, 3.0, 4.0], 50) == 2.5
    assert percentile([7.0], 10) == 7.0
    with pytest.raises(ValueError):
        percentile([], 50)
