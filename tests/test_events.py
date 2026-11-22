from __future__ import annotations

import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from agentoversight.events import (
    GENESIS,
    EventError,
    load_events,
    params_digest,
    parse_event,
    stamp,
    verify_anchor,
    verify_chain,
)

from .conftest import Log


def _log(n: int) -> Log:
    log = Log()
    for i in range(n):
        log.add("tool_call", action=f"a{i}", tool="pay", params={"amount": i}, status="executed")
    return log


def codes(fs: list[object]) -> set[str]:
    return {f.code for f in fs}  # type: ignore[attr-defined]


def test_clean_chain() -> None:
    evs = _log(5).events(chained=True)
    assert verify_chain(evs) == []
    assert evs[0].raw["prev"] == GENESIS
    assert verify_chain([]) == []


def test_unchained_and_partial() -> None:
    evs = _log(3).events()
    assert codes(verify_chain(evs)) == {"AO-LOG-UNCHAINED"}
    raws = stamp(_log(3).raws)
    del raws[1]["hash"]
    fs = verify_chain([parse_event(r, "t") for r in raws])
    assert "AO-LOG-PARTIAL-CHAIN" in codes(fs)


def test_time_going_backwards() -> None:
    log = _log(2)
    log.add("output", after=-30)
    assert "AO-LOG-TIME" in codes(verify_chain(log.events(chained=True)))


@settings(max_examples=60)
@given(st.integers(2, 12), st.data())
def test_any_edit_is_detected(n: int, data: st.DataObject) -> None:
    raws = stamp(_log(n).raws)
    i = data.draw(st.integers(0, n - 1))
    raws[i]["params"] = {"amount": data.draw(st.integers(n + 1, 10**9))}
    fs = verify_chain([parse_event(r, "t") for r in raws])
    assert any(f.code == "AO-LOG-HASH" and f.event_seq == i + 1 for f in fs)


@settings(max_examples=60)
@given(st.integers(3, 12), st.data())
def test_any_deletion_or_swap_is_detected(n: int, data: st.DataObject) -> None:
    raws = stamp(_log(n).raws)
    i = data.draw(st.integers(0, n - 2))
    deleted = data.draw(st.booleans())
    if deleted:
        del raws[i]
    else:
        raws[i], raws[i + 1] = raws[i + 1], raws[i]
    fs = codes(verify_chain([parse_event(r, "t") for r in raws]))
    assert "AO-LOG-LINK" in fs
    # Dropping the very first event leaves no gap to see in seq; the chain still catches it.
    if not (deleted and i == 0):
        assert "AO-LOG-SEQ" in fs


def test_rewritten_tail_passes_chain_but_fails_anchor() -> None:
    raws = stamp(_log(6).raws)
    anchor = (6, str(raws[-1]["hash"]))
    raws[3]["params"] = {"amount": 999}
    rewritten = stamp(raws)
    evs = [parse_event(r, "t") for r in rewritten]
    assert verify_chain(evs) == []
    assert codes(verify_anchor(evs, *anchor)) == {"AO-LOG-ANCHOR"}
    ok = [parse_event(r, "t") for r in stamp(_log(6).raws)]
    assert verify_anchor(ok, *anchor) == []
    assert codes(verify_anchor(ok[:3], *anchor)) == {"AO-LOG-ANCHOR"}


@given(st.dictionaries(st.text(min_size=1, max_size=5), st.integers() | st.text(max_size=5), max_size=6))
def test_params_digest_ignores_key_order(d: dict[str, object]) -> None:
    rev = dict(reversed(list(d.items())))
    assert params_digest(d) == params_digest(rev)


@pytest.mark.parametrize(
    "line",
    [
        "[]",
        '{"seq": "1", "ts": "2026-11-01T00:00:00Z", "type": "x", "use_case": "u"}',
        '{"seq": 1, "ts": "2026-11-01T00:00:00", "type": "x", "use_case": "u"}',
        '{"seq": 1, "ts": "yesterday", "type": "x", "use_case": "u"}',
        '{"seq": 1, "ts": "2026-11-01T00:00:00Z", "type": "", "use_case": "u"}',
        '{"seq": 1, "ts": "2026-11-01T00:00:00Z", "type": "x"}',
        "{not json",
    ],
)
def test_bad_lines(tmp_path: Path, line: str) -> None:
    p = tmp_path / "log.jsonl"
    p.write_text(line + "\n")
    with pytest.raises(EventError):
        load_events(p)


def test_load_skips_blank_lines(tmp_path: Path) -> None:
    p = tmp_path / "log.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in _log(2).raws) + "\n\n")
    assert len(load_events(p)) == 2
