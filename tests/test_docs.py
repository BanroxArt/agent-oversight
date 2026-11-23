from __future__ import annotations

import re
from pathlib import Path

from agentoversight.codes import CODES

ROOT = Path(__file__).resolve().parents[1]


def test_every_code_is_documented_and_no_stale_codes() -> None:
    doc = (ROOT / "docs" / "codes.md").read_text()
    documented = set(re.findall(r"`((?:AO|OV)-[A-Z0-9-]+)`", doc))
    assert documented == set(CODES)


def test_every_emitted_code_is_registered() -> None:
    src = "".join(
        p.read_text() for p in (ROOT / "src" / "agentoversight").glob("*.py") if p.name != "codes.py"
    )
    emitted = set(re.findall(r'"((?:AO|OV)-[A-Z0-9]+(?:-[A-Z0-9]+)*)"', src))
    assert emitted <= set(CODES)
    assert set(CODES) - emitted == set()


def test_components_are_framework_sections() -> None:
    valid = {f"2.{i}" for i in range(1, 17)} | {"-"}
    assert {c for c, _ in CODES.values()} <= valid


def test_self_approval_is_not_attributed_to_the_framework() -> None:
    # The framework never mentions self-approval; the check is our own.
    assert CODES["AO-REVIEW-SELF"][0] == "-"
    row = next(
        line
        for line in (ROOT / "docs" / "codes.md").read_text().splitlines()
        if line.startswith("| `AO-REVIEW-SELF`")
    )
    assert "None (this tool's own check)" in row


def test_docs_component_column_matches_codes() -> None:
    rows = re.findall(
        r"^\| `((?:AO|OV)-[A-Z0-9-]+)` \| ([^|]+) \|",
        (ROOT / "docs" / "codes.md").read_text(),
        re.M,
    )
    assert rows
    for code, comp in rows:
        want = CODES[code][0]
        got = comp.strip()
        if want == "-":
            assert got.startswith("None"), code
        else:
            assert got.split(" ", 1)[0] == want, code


def test_framework_is_not_described_as_rules_for_banks() -> None:
    names = ["README.md", "llms.txt", "SKILL.md", "CITATION.cff", "CHANGELOG.md", "docs/sources.md"]
    text = " ".join((ROOT / n).read_text() for n in names)
    text = re.sub(r"\s+", " ", text).lower()
    for phrase in ("framework asks", "bulletin asks", "framework requires", "bulletin requires"):
        assert phrase not in text, phrase
    assert "bank ai use" not in text
