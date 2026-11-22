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
    valid = {f"2.{i}" for i in range(1, 17)}
    assert {c for c, _ in CODES.values()} <= valid
