from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentoversight.cli import main

EX = Path(__file__).resolve().parents[1] / "examples"
MAN = str(EX / "manifests")
LOG = str(EX / "agent-log.jsonl")


def test_lint_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["lint", MAN]) == 1
    out = capsys.readouterr().out
    assert "servicing-chat 1: Tier 2 (High), declared 3" in out
    assert main(["lint", str(EX / "manifests" / "credit-memo-drafter.toml")]) == 0
    assert main(["lint", str(EX / "manifests" / "credit-memo-drafter.toml"), "--fail-on", "info"]) == 0
    capsys.readouterr()
    assert main(["lint", MAN, "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert {t["use_case"] for t in data["tiers"]} == {
        "ap-payment-agent",
        "credit-memo-drafter",
        "servicing-chat",
    }


def test_tier_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["tier", MAN, "--json"]) == 0
    tiers = {(t["use_case"], t["version"]): t["tier"] for t in json.loads(capsys.readouterr().out)}
    assert tiers[("servicing-chat", "1")] == 2 and tiers[("credit-memo-drafter", "1")] == 3


def test_replay_and_oversight(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["replay", "-m", MAN, "--json", "--", LOG]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["summary"]["events"] > 700
    assert main(["oversight", "-m", MAN, "--", LOG]) == 0  # oversight findings are warnings
    assert "rev-kim" in capsys.readouterr().out
    assert main(["oversight", "-m", MAN, "--fail-on", "warn", "--json", "--", LOG]) == 1


def test_chain_verify_and_anchor(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    raw = tmp_path / "raw.jsonl"
    lines = [
        json.dumps({"seq": i, "ts": f"2026-11-10T12:00:0{i}Z", "type": "invoke", "use_case": "u"})
        for i in (1, 2, 3)
    ]
    raw.write_text("\n".join(lines) + "\n")
    out = tmp_path / "chained.jsonl"
    assert main(["chain", str(raw), "-o", str(out)]) == 0
    err = capsys.readouterr().err
    last_hash = err.strip().split()[-1]
    assert main(["verify-log", str(out), "--anchor", f"3:{last_hash}"]) == 0
    assert main(["verify-log", str(out), "--anchor", f"3:{'0' * 64}"]) == 1
    assert main(["verify-log", str(out), "--anchor", "bad"]) == 2
    assert main(["verify-log", str(raw), "--json"]) == 0
    assert main(["chain", str(raw)]) == 0
    assert capsys.readouterr().out.count('"hash"') == 3
    (tmp_path / "bad.jsonl").write_text("[1]\n")
    assert main(["chain", str(tmp_path / "bad.jsonl")]) == 2
    (tmp_path / "bad2.jsonl").write_text("{x\n")
    assert main(["chain", str(tmp_path / "bad2.jsonl")]) == 2


def test_reconstruct_and_verify_pack(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["reconstruct", "-m", MAN, "--", LOG, "act-00091"]) == 0
    assert "AO-REVIEW-PARAMS-CHANGED" in capsys.readouterr().out
    assert main(["reconstruct", "-m", MAN, "--json", "--", LOG, "act-00091"]) == 0
    pack = tmp_path / "pack.json"
    pack.write_text(capsys.readouterr().out)
    assert main(["verify-pack", str(pack)]) == 0
    pack.write_text(pack.read_text().replace('"amount": 48000', '"amount": 4800'))
    assert main(["verify-pack", str(pack)]) == 1
    pack.write_text("nope")
    assert main(["verify-pack", str(pack)]) == 2
    pack.write_text("[]")
    assert main(["verify-pack", str(pack)]) == 2
    assert main(["reconstruct", "-m", MAN, "--", LOG, "act-none"]) == 2


def test_input_errors_exit_2(tmp_path: Path) -> None:
    assert main(["lint", str(tmp_path / "missing.toml")]) == 2
    bad = tmp_path / "bad.toml"
    bad.write_text('schema = "agentoversight/1"\n')
    assert main(["lint", str(bad)]) == 2
