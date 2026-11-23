"""The agent's activity log: JSON Lines, one event per line, optionally hash-chained.

Component 2.14 of the OCC framework says inputs, outputs, context, retrieved sources, tool calls,
approvals, overrides and actions "may provide evidence needed to reconstruct a material decision or
event", and that model, prompt, tool and permission changes "may be logged". This module reads such
a log and checks that it has not been edited after the fact.

Each event is a JSON object with at least ``seq`` (integer), ``ts`` (ISO 8601 with offset),
``type`` and ``use_case``. A chained log also carries ``prev`` and ``hash``: ``hash`` is SHA-256 of
the event's canonical JSON without the ``hash`` key, and ``prev`` is the previous event's ``hash``
(64 zeros for the first event).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from agentoversight.model import Finding, Severity
from agentoversight.timeutil import TimeError, parse_ts

GENESIS = "0" * 64
TYPES = frozenset(
    {
        "invoke",
        "data_access",
        "tool_call",
        "approval",
        "override",
        "change",
        "suspend",
        "resume",
        "output",
        "incident",
    }
)
MAX_LINE = 1 << 20


class EventError(ValueError):
    pass


def canonical(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def params_digest(params: object) -> str:
    """Digest an approval should carry, so a reviewer approves these exact parameters."""
    return sha256_hex(canonical(params))


def event_digest(raw: dict[str, object]) -> str:
    return sha256_hex(canonical({k: v for k, v in raw.items() if k != "hash"}))


@dataclass(frozen=True)
class Event:
    seq: int
    ts: datetime
    type: str
    use_case: str
    raw: dict[str, object]

    def get_str(self, key: str) -> str:
        val = self.raw.get(key)
        return val if isinstance(val, str) else ""

    @property
    def action(self) -> str:
        return self.get_str("action")

    @property
    def session(self) -> str:
        return self.get_str("session")


def parse_event(raw: object, where: str) -> Event:
    if not isinstance(raw, dict):
        raise EventError(f"{where}: event must be a JSON object")
    seq = raw.get("seq")
    if isinstance(seq, bool) or not isinstance(seq, int):
        raise EventError(f"{where}: 'seq' must be an integer")
    etype = raw.get("type")
    if not isinstance(etype, str) or not etype:
        raise EventError(f"{where}: 'type' must be a string")
    uc = raw.get("use_case")
    if not isinstance(uc, str) or not uc:
        raise EventError(f"{where}: 'use_case' must be a string")
    try:
        ts = parse_ts(raw.get("ts"), f"{where}: ts")
    except TimeError as exc:
        raise EventError(str(exc)) from exc
    return Event(seq, ts, etype, uc, raw)


def iter_lines(path: Path) -> Iterator[tuple[int, str]]:
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if len(line) > MAX_LINE:
                raise EventError(f"{path}:{lineno}: line longer than {MAX_LINE} characters")
            if line.strip():
                yield lineno, line


def load_events(path: Path) -> list[Event]:
    out: list[Event] = []
    for lineno, line in iter_lines(path):
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise EventError(f"{path}:{lineno}: {exc.msg}") from exc
        out.append(parse_event(raw, f"{path}:{lineno}"))
    return out


def stamp(raws: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    """Add ``prev`` and ``hash`` to an unchained log, in order. Existing values are replaced."""
    prev = GENESIS
    out: list[dict[str, object]] = []
    for raw in raws:
        ev = {k: v for k, v in raw.items() if k not in ("prev", "hash")}
        ev["prev"] = prev
        ev["hash"] = event_digest(ev)
        prev = str(ev["hash"])
        out.append(ev)
    return out


def verify_chain(events: list[Event]) -> list[Finding]:
    """Check sequence numbers, time order and, when present, the hash chain.

    An edited event fails its own hash. A deleted, inserted or reordered event breaks the link from
    the next one. A log rewritten from some point on with fresh hashes passes the chain, so keep the
    last hash somewhere the agent cannot write (a ticket, a WORM bucket, a daily email) and pass it as
    ``anchor`` to :func:`verify_anchor`.
    """
    findings: list[Finding] = []
    if not events:
        return findings
    chained = sum(1 for e in events if "hash" in e.raw)
    if chained == 0:
        findings.append(
            Finding(
                "AO-LOG-UNCHAINED",
                Severity.WARN,
                "log carries no hash chain; edits and deletions cannot be detected",
                evidence={"events": len(events)},
            )
        )
    elif chained < len(events):
        findings.append(
            Finding(
                "AO-LOG-PARTIAL-CHAIN",
                Severity.HIGH,
                "some events carry hashes and some do not",
                evidence={"chained": chained, "events": len(events)},
            )
        )
    prev_hash = GENESIS
    prev_seq: int | None = None
    prev_ts: datetime | None = None
    for ev in events:
        if prev_seq is not None and ev.seq != prev_seq + 1:
            findings.append(
                Finding(
                    "AO-LOG-SEQ",
                    Severity.HIGH,
                    f"sequence jumps from {prev_seq} to {ev.seq}",
                    use_case=ev.use_case,
                    event_seq=ev.seq,
                    evidence={"expected": prev_seq + 1, "got": ev.seq},
                )
            )
        if prev_ts is not None and ev.ts < prev_ts:
            findings.append(
                Finding(
                    "AO-LOG-TIME",
                    Severity.WARN,
                    "timestamp earlier than the previous event",
                    use_case=ev.use_case,
                    event_seq=ev.seq,
                )
            )
        if chained:
            got_hash = ev.raw.get("hash")
            if not isinstance(got_hash, str) or got_hash != event_digest(ev.raw):
                findings.append(
                    Finding(
                        "AO-LOG-HASH",
                        Severity.HIGH,
                        "event content does not match its hash (edited after it was written)",
                        use_case=ev.use_case,
                        event_seq=ev.seq,
                    )
                )
            if ev.raw.get("prev") != prev_hash:
                findings.append(
                    Finding(
                        "AO-LOG-LINK",
                        Severity.HIGH,
                        "event does not link to the one before it (deleted, inserted or reordered)",
                        use_case=ev.use_case,
                        event_seq=ev.seq,
                    )
                )
            prev_hash = got_hash if isinstance(got_hash, str) else ""
        prev_seq = ev.seq
        prev_ts = ev.ts
    return findings


def verify_anchor(events: list[Event], anchor_seq: int, anchor_hash: str) -> list[Finding]:
    """Compare one event's hash with a copy kept outside the agent's reach."""
    for ev in events:
        if ev.seq == anchor_seq:
            if ev.raw.get("hash") == anchor_hash.lower():
                return []
            return [
                Finding(
                    "AO-LOG-ANCHOR",
                    Severity.HIGH,
                    f"event {anchor_seq} hash differs from the anchored copy (log rewritten)",
                    event_seq=anchor_seq,
                )
            ]
    return [
        Finding(
            "AO-LOG-ANCHOR",
            Severity.HIGH,
            f"anchored event {anchor_seq} is missing from the log",
            event_seq=anchor_seq,
        )
    ]
