"""Small statistics used by the oversight analytics. Standard library only."""

from __future__ import annotations

import math
from collections.abc import Sequence


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (95% by default)."""
    if n <= 0:
        return (0.0, 1.0)
    if not 0 <= k <= n:
        raise ValueError("k must be between 0 and n")
    p = k / n
    z2 = z * z
    denom = 1 + z2 / n
    centre = (p + z2 / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def zero_event_upper(n: int, alpha: float = 0.05) -> float:
    """Exact one-sided upper bound on a rate after ``n`` trials with no events.

    Clopper-Pearson with zero successes reduces to 1 - alpha**(1/n); for 95% this is close to the
    "rule of three", 3/n.
    """
    if n <= 0:
        return 1.0
    return 1.0 - math.pow(alpha, 1.0 / n)


def burst_mask(times: Sequence[float], window: float, count: int) -> list[bool]:
    """Mark every item that sits in some window of ``window`` seconds holding ``count`` or more items.

    ``times`` must be sorted. Two pointers and a difference array: O(n).
    """
    n = len(times)
    if count <= 1:
        return [True] * n
    diff = [0] * (n + 1)
    r = 0
    for i in range(n):
        r = max(r, i)
        while r + 1 < n and times[r + 1] - times[i] <= window:
            r += 1
        if r - i + 1 >= count:
            diff[i] += 1
            diff[r + 1] -= 1
    out: list[bool] = []
    run = 0
    for i in range(n):
        run += diff[i]
        out.append(run > 0)
    return out


def runs(mask: Sequence[bool]) -> list[tuple[int, int]]:
    """Index ranges [start, end] of consecutive True values."""
    out: list[tuple[int, int]] = []
    start: int | None = None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def max_in_window(times: Sequence[float], window: float) -> tuple[int, int]:
    """Largest number of items in any half-open window [t, t + window), and where it starts."""
    best, best_i, j = 0, 0, 0
    for i in range(len(times)):
        j = max(j, i)
        while j < len(times) and times[j] - times[i] < window:
            j += 1
        if j - i > best:
            best, best_i = j - i, i
    return best, best_i


def percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile, q in [0, 100]."""
    if not values:
        raise ValueError("no values")
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    pos = (len(xs) - 1) * q / 100.0
    lo = math.floor(pos)
    hi = math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)
