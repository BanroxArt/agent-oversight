"""Timestamps. Every time in a manifest or log must carry its own UTC offset."""

from __future__ import annotations

from datetime import UTC, datetime


class TimeError(ValueError):
    pass


def parse_ts(value: object, where: str) -> datetime:
    if not isinstance(value, str):
        raise TimeError(f"{where}: timestamp must be a string, got {type(value).__name__}")
    try:
        ts = datetime.fromisoformat(value)
    except ValueError as exc:
        raise TimeError(f"{where}: not an ISO 8601 timestamp: {value!r}") from exc
    if ts.tzinfo is None or ts.utcoffset() is None:
        raise TimeError(f"{where}: timestamp has no UTC offset: {value!r}")
    return ts.astimezone(UTC)


def fmt_ts(ts: datetime) -> str:
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
