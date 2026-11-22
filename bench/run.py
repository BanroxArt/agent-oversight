"""Timing on a synthetic log. Usage: PYTHONPATH=src python bench/run.py [N_ACTIONS]"""

from __future__ import annotations

import random
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agentoversight.events import params_digest, parse_event, stamp, verify_chain
from agentoversight.manifest import Registry, load_manifests
from agentoversight.oversight import analyze
from agentoversight.replay import replay

ROOT = Path(__file__).resolve().parents[1]


def build(n: int) -> list[dict[str, object]]:
    rng = random.Random(7)
    t = datetime(2026, 11, 3, tzinfo=UTC)
    raws: list[dict[str, object]] = []

    def add(etype: str, **kw: object) -> None:
        raws.append(
            {
                "seq": len(raws) + 1,
                "ts": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "type": etype,
                "use_case": "ap-payment-agent",
            }
            | kw
        )

    for i in range(n):
        s = f"s{i}"
        amount = rng.randint(100, 20000)
        p = {
            "amount": amount,
            "payee_source": "vendor_master",
            "invoice_id": f"INV-{rng.randint(100000, 999999)}",
        }
        add("invoke", principal="svc:ap-scheduler", session=s)
        add("data_access", source="vendor_master", session=s)
        if amount > 10000:
            opened = t
            t += timedelta(seconds=rng.randint(30, 200))
            add(
                "approval",
                action=f"a{i}",
                reviewer=rng.choice(["rev-ana", "rev-kim"]),
                decision="approve",
                opened=opened.strftime("%Y-%m-%dT%H:%M:%SZ"),
                params_sha256=params_digest(p),
            )
        add("tool_call", action=f"a{i}", tool="pay_ach", params=p, status="executed", session=s)
        t += timedelta(seconds=rng.randint(60, 240))
    return raws


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50000
    reg = Registry(load_manifests([ROOT / "examples" / "manifests"]))
    t0 = time.perf_counter()
    raws = stamp(build(n))
    t1 = time.perf_counter()
    events = [parse_event(r, "bench") for r in raws]
    t2 = time.perf_counter()
    chain = verify_chain(events)
    t3 = time.perf_counter()
    res = replay(events, reg)
    t4 = time.perf_counter()
    _, ov = analyze(events, reg)
    t5 = time.perf_counter()
    print(f"actions {n}, events {len(events)}")
    print(f"build + stamp   {t1 - t0:7.2f} s")
    print(f"parse           {t2 - t1:7.2f} s")
    print(f"verify chain    {t3 - t2:7.2f} s  ({len(chain)} findings)")
    print(f"replay          {t4 - t3:7.2f} s  ({len(res.findings)} findings)")
    print(f"oversight       {t5 - t4:7.2f} s  ({len(ov)} findings)")
    print(f"replay per event {1e6 * (t4 - t3) / len(events):.1f} us")


if __name__ == "__main__":
    main()
