"""Rebuild one material action from the log, as a hashed evidence pack.

Framework component 2.14: inputs, outputs, context, retrieved sources, tool calls, approvals,
overrides and actions "may provide evidence needed to reconstruct a material decision or event",
and model, prompt, tool and permission changes may be linked to testing and approval evidence.

The pack holds the original events (so their own hashes can be rechecked), the manifest version
that applied, the configuration in effect, any replay findings for the action, and a SHA-256 over
the whole pack.
"""

from __future__ import annotations

import json
from typing import Any

from agentoversight.events import Event, canonical, event_digest, sha256_hex
from agentoversight.manifest import Registry
from agentoversight.model import Finding
from agentoversight.timeutil import fmt_ts

PACK_SCHEMA = "agentoversight-pack/1"


class PackError(ValueError):
    pass


def build_pack(events: list[Event], reg: Registry, action: str, findings: list[Finding]) -> dict[str, Any]:
    calls = [e for e in events if e.type == "tool_call" and e.action == action]
    if not calls:
        raise PackError(f"no tool_call with action {action!r} in the log")
    call = calls[-1]
    uc = call.use_case
    session = call.session
    selected: list[Event] = []
    config: dict[str, dict[str, object]] = {}
    for e in events:
        if e.use_case != uc or (e.seq > call.seq and e.action != action):
            continue
        if e.type == "change" and e.seq < call.seq:
            what = e.get_str("what") or "unspecified"
            config[what] = {
                "to": e.raw.get("to"),
                "seq": e.seq,
                "at": fmt_ts(e.ts),
                "approval_ref": e.get_str("approval_ref"),
                "test_ref": e.get_str("test_ref"),
            }
            continue
        same_session = bool(session) and e.session == session
        brake = e.type in ("suspend", "resume") and e.seq < call.seq
        if e.action == action or (same_session and e.seq <= call.seq) or brake:
            selected.append(e)
    m = reg.at(uc, call.ts)
    pack: dict[str, Any] = {
        "schema": PACK_SCHEMA,
        "action": action,
        "use_case": uc,
        "executed_at": fmt_ts(call.ts),
        "tool": call.get_str("tool"),
        "status": call.get_str("status") or "executed",
        "manifest": None
        if m is None
        else {"id": m.id, "version": m.version, "effective": fmt_ts(m.effective), "source": m.source},
        "configuration_in_effect": dict(sorted(config.items())),
        "events": [e.raw for e in selected],
        "findings": [f.as_dict() for f in findings if f.action == action or f.event_seq == call.seq],
    }
    pack["pack_sha256"] = sha256_hex(canonical(pack))
    return pack


def verify_pack(pack: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    if pack.get("schema") != PACK_SCHEMA:
        problems.append("unknown pack schema")
    claimed = pack.get("pack_sha256")
    body = {k: v for k, v in pack.items() if k != "pack_sha256"}
    if not isinstance(claimed, str) or claimed != sha256_hex(canonical(body)):
        problems.append("pack_sha256 does not match the pack content")
    evs = pack.get("events")
    if not isinstance(evs, list):
        problems.append("events missing")
        return problems
    for raw in evs:
        if not isinstance(raw, dict):
            problems.append("event is not an object")
            continue
        if "hash" in raw and raw.get("hash") != event_digest(raw):
            problems.append(f"event seq {raw.get('seq')} does not match its own hash")
    return problems


def render_markdown(pack: dict[str, Any]) -> str:
    lines = [
        f"# Reconstruction: action {pack['action']}",
        "",
        f"- Use case: {pack['use_case']}",
        f"- Tool: {pack['tool']} ({pack['status']}) at {pack['executed_at']}",
    ]
    man = pack.get("manifest")
    if isinstance(man, dict):
        lines.append(
            f"- Boundary in effect: {man['id']} version {man['version']} (effective {man['effective']})"
        )
    else:
        lines.append("- Boundary in effect: none")
    lines.append(f"- Pack SHA-256: `{pack['pack_sha256']}`")
    lines += ["", "## Configuration in effect", ""]
    cfg = pack.get("configuration_in_effect") or {}
    if not cfg:
        lines.append("No change events before this action.")
    else:
        lines += ["| What | Value | Since | Approval | Test |", "|---|---|---|---|---|"]
        for what, c in cfg.items():
            lines.append(
                f"| {what} | {json.dumps(c['to'])} | {c['at']} | {c['approval_ref'] or 'none'} | "
                f"{c['test_ref'] or 'none'} |"
            )
    lines += ["", "## Timeline", "", "| Seq | When | Who | What | Detail |", "|---|---|---|---|---|"]
    for raw in pack["events"]:
        who = raw.get("principal") or raw.get("reviewer") or raw.get("by") or ""
        detail = _detail(raw)
        lines.append(f"| {raw.get('seq')} | {raw.get('ts')} | {who} | {raw.get('type')} | {detail} |")
    lines += ["", "## Findings for this action", ""]
    if not pack["findings"]:
        lines.append("None.")
    for f in pack["findings"]:
        lines.append(f"- `{f['code']}` ({f['severity']}): {f['message']}")
    return "\n".join(lines) + "\n"


def _detail(raw: dict[str, Any]) -> str:
    t = raw.get("type")
    if t == "tool_call":
        return f"{raw.get('tool')} {json.dumps(raw.get('params', {}), sort_keys=True)}".replace("|", "\\|")
    if t == "approval":
        return f"{raw.get('decision', 'approve')} of {raw.get('action')}"
    if t == "data_access":
        return str(raw.get("source", ""))
    if t == "output":
        return f"{raw.get('chars', '?')} chars, sha256 {str(raw.get('sha256', ''))[:12]}"
    if t == "override":
        return f"{raw.get('reason', '')}".replace("|", "\\|")
    return ""
