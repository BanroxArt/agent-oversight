"""Command line.

Subcommands: lint, tier, replay, oversight, chain, verify-log, reconstruct, verify-pack.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agentoversight import __version__
from agentoversight.events import EventError, iter_lines, load_events, stamp, verify_anchor, verify_chain
from agentoversight.lint import diff_versions, inventory, lint_manifest
from agentoversight.manifest import ManifestError, Registry, load_manifests
from agentoversight.model import Finding, Severity, worst
from agentoversight.oversight import OversightConfig, analyze
from agentoversight.reconstruct import PackError, build_pack, render_markdown, verify_pack
from agentoversight.replay import replay
from agentoversight.report import dump_json, findings_text, reviewers_text, tier_json, tier_text


def _exit(findings: list[Finding], fail_on: str) -> int:
    w = worst(findings)
    return 1 if w is not None and w >= Severity.parse(fail_on) else 0


def _anchor(value: str | None) -> tuple[int, str] | None:
    if value is None:
        return None
    seq, _, digest = value.partition(":")
    if not seq.isdigit() or len(digest) != 64:
        raise argparse.ArgumentTypeError("--anchor must be SEQ:SHA256")
    return int(seq), digest


def _registry(paths: list[Path]) -> Registry:
    return Registry(load_manifests(paths))


def cmd_lint(a: argparse.Namespace) -> int:
    ms = load_manifests(a.manifests)
    reg = Registry(ms)
    findings = [f for m in ms for f in lint_manifest(m)] + diff_versions(reg) + inventory(reg)
    if a.json:
        sys.stdout.write(dump_json({"tiers": tier_json(ms), "findings": [f.as_dict() for f in findings]}))
    else:
        sys.stdout.write(tier_text(ms))
        sys.stdout.write("\n")
        sys.stdout.write(findings_text(findings))
    return _exit(findings, a.fail_on)


def cmd_tier(a: argparse.Namespace) -> int:
    ms = load_manifests(a.manifests)
    sys.stdout.write(dump_json(tier_json(ms)) if a.json else tier_text(ms))
    return 0


def cmd_replay(a: argparse.Namespace) -> int:
    reg = _registry(a.manifests)
    events = load_events(a.log)
    findings = verify_chain(events)
    anchor = _anchor(a.anchor)
    if anchor is not None:
        findings += verify_anchor(events, *anchor)
    result = replay(events, reg, a.suspend_grace)
    stats, ov = analyze(events, reg, OversightConfig(min_items=a.min_items))
    findings += result.findings + ov
    if a.json:
        sys.stdout.write(
            dump_json(
                {
                    "summary": result.summary(),
                    "reviewers": [s.as_dict() for s in stats],
                    "findings": [f.as_dict() for f in findings],
                }
            )
        )
    else:
        summ = result.summary()
        sys.stdout.write(f"events: {summ['events']}\n")
        sys.stdout.write(f"executed actions: {summ['executed_actions']}\n")
        sys.stdout.write(f"approved before execution: {summ['approved_before_execution']}\n\n")
        sys.stdout.write(reviewers_text(stats))
        sys.stdout.write("\n")
        sys.stdout.write(findings_text(findings))
    return _exit(findings, a.fail_on)


def cmd_oversight(a: argparse.Namespace) -> int:
    reg = _registry(a.manifests)
    events = load_events(a.log)
    stats, findings = analyze(events, reg, OversightConfig(min_items=a.min_items))
    if a.json:
        sys.stdout.write(
            dump_json(
                {
                    "reviewers": [s.as_dict() for s in stats],
                    "findings": [f.as_dict() for f in findings],
                }
            )
        )
    else:
        sys.stdout.write(reviewers_text(stats))
        sys.stdout.write("\n")
        sys.stdout.write(findings_text(findings))
    return _exit(findings, a.fail_on)


def cmd_chain(a: argparse.Namespace) -> int:
    raws = []
    for lineno, line in iter_lines(a.log):
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise EventError(f"{a.log}:{lineno}: {exc.msg}") from exc
        if not isinstance(obj, dict):
            raise EventError(f"{a.log}:{lineno}: event must be a JSON object")
        raws.append(obj)
    out = stamp(raws)
    text = "".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n" for e in out)
    if a.output:
        a.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    if out:
        sys.stderr.write(f"last event seq {out[-1].get('seq')} hash {out[-1]['hash']}\n")
    return 0


def cmd_verify_log(a: argparse.Namespace) -> int:
    events = load_events(a.log)
    findings = verify_chain(events)
    anchor = _anchor(a.anchor)
    if anchor is not None:
        findings += verify_anchor(events, *anchor)
    sys.stdout.write(dump_json([f.as_dict() for f in findings]) if a.json else findings_text(findings))
    return _exit(findings, "high")


def cmd_reconstruct(a: argparse.Namespace) -> int:
    reg = _registry(a.manifests)
    events = load_events(a.log)
    result = replay(events, reg)
    pack = build_pack(events, reg, a.action, result.findings)
    sys.stdout.write(dump_json(pack) if a.json else render_markdown(pack))
    return 0


def cmd_verify_pack(a: argparse.Namespace) -> int:
    try:
        pack = json.loads(a.pack.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.stderr.write(f"{a.pack}: not JSON: {exc.msg}\n")
        return 2
    if not isinstance(pack, dict):
        sys.stderr.write(f"{a.pack}: not a pack\n")
        return 2
    problems = verify_pack(pack)
    for p in problems:
        sys.stdout.write(f"FAIL {p}\n")
    if not problems:
        sys.stdout.write("ok\n")
    return 1 if problems else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agentoversight",
        description="Purpose boundaries, review evidence and reconstruction for AI agents. "
        "Engineering checklist, not legal advice.",
    )
    p.add_argument("--version", action="version", version=f"agentoversight {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def manifests_arg(sp: argparse.ArgumentParser, positional: bool) -> None:
        if positional:
            sp.add_argument("manifests", nargs="+", type=Path, help="manifest files or directories")
        else:
            sp.add_argument("--manifests", "-m", nargs="+", type=Path, required=True)

    sp = sub.add_parser("lint", help="check manifests, version changes and shared exposure")
    manifests_arg(sp, True)
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--fail-on", default="high", choices=["info", "warn", "high"])
    sp.set_defaults(func=cmd_lint)

    sp = sub.add_parser("tier", help="composite tier for each manifest, with reasons")
    manifests_arg(sp, True)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_tier)

    sp = sub.add_parser("replay", help="check a log against the manifests in effect")
    manifests_arg(sp, False)
    sp.add_argument("log", type=Path)
    sp.add_argument("--anchor", help="SEQ:SHA256 of an event hash kept outside the log")
    sp.add_argument("--suspend-grace", type=float, default=900.0, help="seconds, when no halt target is set")
    sp.add_argument("--min-items", type=int, default=20, help="decisions needed before rate findings")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--fail-on", default="high", choices=["info", "warn", "high"])
    sp.set_defaults(func=cmd_replay)

    sp = sub.add_parser("oversight", help="reviewer analytics only")
    manifests_arg(sp, False)
    sp.add_argument("log", type=Path)
    sp.add_argument("--min-items", type=int, default=20)
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--fail-on", default="high", choices=["info", "warn", "high"])
    sp.set_defaults(func=cmd_oversight)

    sp = sub.add_parser("chain", help="add prev/hash fields to an unchained log")
    sp.add_argument("log", type=Path)
    sp.add_argument("-o", "--output", type=Path)
    sp.set_defaults(func=cmd_chain)

    sp = sub.add_parser("verify-log", help="check sequence, time order and hash chain")
    sp.add_argument("log", type=Path)
    sp.add_argument("--anchor")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_verify_log)

    sp = sub.add_parser("reconstruct", help="evidence pack for one action")
    manifests_arg(sp, False)
    sp.add_argument("log", type=Path)
    sp.add_argument("action")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_reconstruct)

    sp = sub.add_parser("verify-pack", help="recheck a JSON evidence pack")
    sp.add_argument("pack", type=Path)
    sp.set_defaults(func=cmd_verify_pack)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    a = parser.parse_args(argv)
    try:
        rc: int = a.func(a)
    except (ManifestError, EventError, PackError, argparse.ArgumentTypeError, OSError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    return rc
