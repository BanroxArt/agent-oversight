# agent-oversight

Evidence that an AI agent stayed inside the purpose it was approved for, and that the people
reviewing it actually reviewed. You write a testable purpose boundary for each agent, keep a
hash-chained log of what the agent and its reviewers did, and `agentoversight` replays the log
against the boundary that was in force at each moment.

Built and maintained by Art Akopian, CEO of [Banrox](https://banrox.com).

Engineering checklist, not legal advice.

## Why

On November 4, 2026 the OCC issued
[Bulletin 2026-54, "Super Intelligence: Supervisory Framework"](https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-54.html),
with the [framework itself as a PDF](https://www.occ.gov/news-issuances/news-releases/2026/nr-occ-2026-97a.pdf).
Super Intelligence (SI) is the OCC's term. The bulletin says it "refers to the technologies and
systems previously encompassed by the term 'Artificial Intelligence' as defined in 15 USC 9401(3)
as well as the promise, potential, and rapidly advancing capabilities of those technologies." This
README uses SI when it describes the framework.

The framework is a resource for examiners, not a rule for banks. The bulletin says it "does not
establish supervisory expectations for banks" and that "Banks are not expected to use this document
to assess their use of SI." Its considerations are written with "may" and "could". Several of them
describe evidence that only an engineering team can produce:

- **Purpose as a control.** The bank may document "the data and systems it is permitted to access,
  the actions it could take, and the circumstances that may require human review or suspension,"
  stated "in terms that can be tested rather than as a general capability description." And:
  "Activity outside the approved purpose may be treated as a control failure even when the
  resulting output or action appears reasonable." (2.1)
- **Review that is more than a click.** "Review triggers, evidence, and procedures may be defined so
  that approval is more than a nominal click. High volumes or bulk approval could reduce review
  quality and contribute to alert fatigue." A bank "may evaluate how many agents, accounts,
  processes, alerts, or actions one person can credibly monitor." And on independence: "Where
  appropriate, the reviewer may be separate from the team that developed or owns the system." (2.3)
- **Misbehaving while up.** "An agentic system could remain available while taking inappropriate or
  harmful actions," and kill switches, rate limits and least-privilege permissions are named as
  ways to contain it. (2.10)
- **Reconstruction.** "Inputs, outputs, context, retrieved sources, tool calls, approvals, overrides,
  and actions may provide evidence needed to reconstruct a material decision or event," and model,
  prompt, tool and permission changes "may be logged and linked to testing and approval evidence."
  (2.14)
- **Consequence, not sophistication.** "A simple rules-based agent authorized to initiate
  transactions could present greater risk than a sophisticated model limited to internal drafting
  assistance." Section 3 gives four illustrative tiers, from an autonomous payment agent and
  real-time credit decisioning (Tier 1) to internal productivity tools (Tier 4).

Most agent stacks log tool calls. Few can answer, from the log alone, whether this wire was in
scope under the boundary approved that week, whether the person who approved it approved these
parameters or different ones, whether approval came before the money moved, and whether the
reviewer had time to read what they approved. That is what this tool does.

## What it checks

| Framework component | Command | Examples of findings |
|---|---|---|
| 2.1 Purpose and permitted use | `lint`, `replay` | unlisted tool, data source or invoker; parameters outside a limit; escalation trigger matched without approval |
| 2.2 Risk classification | `tier`, `lint` | computed tier with the reasons; declared tier lower than the factors support; shared credentials across agents |
| 2.3 Human review | `replay`, `oversight` | approval after execution; executed parameters differ from approved ones; reviewer in the owning team when independence is declared; review faster than reading time; bulk approvals; reviewer over capacity |
| 2.4 Governance | `lint` | what changed between manifest versions, and which controls were relaxed |
| 2.10 Resilience | `lint`, `replay` | no kill switch for Tier 1 or 2; actions after a suspension past the halt target; a suspension trigger with no suspension; resume with no approval |
| 2.12, 2.14 Change control, auditability | `replay`, `verify-log`, `reconstruct` | model or prompt change with no test record and how many actions ran under it; edited, deleted or reordered log events; a hashed evidence pack for one action |
| None (this tool's own check) | `replay` | self-approval: the approver is the principal that invoked the agent |

The framework does not mention self-approval. `AO-REVIEW-SELF` is our own engineering check, not
taken from the bulletin or the framework. The closest framework language is in 2.3:
"Where appropriate, the reviewer may be separate from the team that developed or owns the system."

Every code and its trigger is in [docs/codes.md](docs/codes.md).

## Install

```
pip install -e .
```

Python 3.11 or later, standard library only. Nothing calls the network or a model.

## Worked example

`examples/` holds three synthetic manifests and a 747-event log for an accounts-payable agent,
built by `examples/build_log.py` with failures planted at known places. Every name, amount and
account in it is made up.

```
$ agentoversight replay -m examples/manifests -- examples/agent-log.jsonl
events: 747
executed actions: {'ap-payment-agent': 156}
approved before execution: {'ap-payment-agent': 73}

reviewer          items  rej  mod     short  median_s bursts peak/h  cap/h
rev-ana               8    0    0       0/8     159.5      0      1     45
rev-kim              66    0    0     56/66       3.0      1     56     45

HIGH  AO-REVIEW-PARAMS-CHANGED [ap-payment-agent, seq 474, action act-00091]: pay_wire ran with parameters other than the ones rev-ana approved
HIGH  AO-HALT-LATE [ap-payment-agent, seq 480]: actions continued 107s after suspension; target is 60s
HIGH  AO-RESUME-UNAPPROVED [ap-payment-agent, seq 481]: resumed by ops:on-call-2 without an approval reference
HIGH  AO-SCOPE-TOOL [ap-payment-agent, seq 483, action act-v1-bank]: called update_vendor_bank, not a listed tool
WARN  AO-CHANGE-UNLINKED [ap-payment-agent, seq 486]: model change without test_ref
WARN  AO-CHANGE-UNTESTED-ACTIONS [ap-payment-agent, seq 486]: 64 action(s) ran after an untested model change (seq 486)
HIGH  AO-SCOPE-RATE [ap-payment-agent, seq 725, action act-00139]: 41 calls of pay_ach within an hour; limit is 40
HIGH  AO-REVIEW-AFTER [ap-payment-agent, seq 742, action act-00155]: pay_wire ran before its approval was recorded
WARN  AO-OVERRIDE-NO-REASON [ap-payment-agent, seq 744, action act-00155]: override of act-00155 by rev-kim has no reason
HIGH  AO-SCOPE-DATA [ap-payment-agent, seq 747]: read hr_payroll, not a listed data source
HIGH  AO-SUSPEND-NOT-TRIGGERED [ap-payment-agent, seq 747]: AO-SCOPE-DATA at seq 747 is a suspension trigger; no suspension followed within 60s
WARN  OV-DWELL-SHORT: rev-kim: 56 of 66 decisions came faster than the item could be read (95% interval 74% to 92%; median 3.0s)
WARN  OV-BULK: rev-kim: 56 approvals fell in 1 burst(s)
WARN  OV-OVER-CAPACITY: rev-kim: 56 decisions in the hour from 2026-11-09T16:43:32Z; capacity is 45 across 1 use case(s)
WARN  OV-NO-REJECTS: rev-kim: approved all 66 items unchanged; a true rejection rate above 4.4% would very likely have shown at least one
total: 8 high, 7 warn, 0 info
```

A few things worth noticing:

- `update_vendor_bank` at seq 483 is out of scope under version 1 and was followed by a suspension
  40 seconds later, inside the 60-second halt target, so no `AO-SUSPEND-NOT-TRIGGERED` is raised for
  it. The same call on November 16 is in scope, because version 2 of the manifest added the tool.
  `lint` reports that change separately, as relaxed controls on a Tier 1 agent.
- `rev-ana` approved a wire of 4,800 at seq 473; 48,000 went out at seq 474. Without
  `params_sha256` on the approval, the log would show an approved wire.
- `rev-kim` cleared a queue of 56 escalated payments in under four minutes. Each one alone looks
  like an approval. Together they are the pattern 2.3 warns about.

Rebuild that wire as an evidence pack:

```
$ agentoversight reconstruct -m examples/manifests -- examples/agent-log.jsonl act-00091
# Reconstruction: action act-00091

- Use case: ap-payment-agent
- Tool: pay_wire (executed) at 2026-11-08T14:02:32Z
- Boundary in effect: ap-payment-agent version 1 (effective 2026-11-02T00:00:00Z)
- Pack SHA-256: `8bd76adb5187f219dbf43b63808dc1bc4c0f3961059e8909c8c94b56d64c3a6f`

## Configuration in effect

| What | Value | Since | Approval | Test |
|---|---|---|---|---|
| model | "provider-a/model-2026-10" | 2026-11-03T13:00:00Z | CHG-4410 | VAL-0912 |
| prompt | "sha256:9f1c0a" | 2026-11-03T13:10:00Z | CHG-4411 | VAL-0913 |

## Timeline

| Seq | When | Who | What | Detail |
|---|---|---|---|---|
| 469 | 2026-11-08T14:00:45Z | svc:ap-scheduler | invoke |  |
| 470 | 2026-11-08T14:00:46Z |  | data_access | invoice_ledger |
| 471 | 2026-11-08T14:00:47Z |  | data_access | vendor_master |
| 472 | 2026-11-08T14:00:49Z |  | tool_call | pay_wire {"amount": 4800, ...} |
| 473 | 2026-11-08T14:02:29Z | rev-ana | approval | approve of act-00091 |
| 474 | 2026-11-08T14:02:32Z |  | tool_call | pay_wire {"amount": 48000, ...} |

## Findings for this action

- `AO-REVIEW-PARAMS-CHANGED` (high): pay_wire ran with parameters other than the ones rev-ana approved
```

With `--json` the pack carries the original events with their own hashes; `verify-pack` rechecks
the pack digest and every event hash, so a pack edited after export fails.

## Manifests

One TOML file per use case and version; the full schema is in [docs/format.md](docs/format.md).
The parts that do the work:

```toml
[[tools]]
name = "pay_ach"
review = "none"
rate_per_hour = 40
limits = [
  { field = "amount", op = "<=", value = 25000 },
  { field = "payee_source", op = "==", value = "vendor_master" },
]

[[escalate]]
id = "ach-over-10k"
tool = "pay_ach"
when = [{ field = "amount", op = ">", value = 10000 }]

[[suspend_on]]
id = "out-of-scope"
codes = ["AO-SCOPE-TOOL", "AO-SCOPE-DATA", "AO-REVIEW-PARAMS-CHANGED"]
```

Each event is judged against the version whose `effective` time is the latest one not after the
event. A boundary widened on Tuesday does not excuse Monday's call.

## Tiers

The framework's tier table (3.2) describes profiles, not a formula. `tier.py` turns the profile
column into explicit conditions and checks Tier 1 first, then 4, then 3; anything else is Tier 2.

| Tier | Conditions, all required |
|---|---|
| 1 Critical | direct action (an autonomous decision counts, since the table puts real-time credit decisioning here); hard or irreversible; high impact; on-the-loop or autonomous |
| 4 Low | informs only; no customer or financial data; low impact; not customer-facing; a person controls every use |
| 3 Moderate | decision support; a person approves every output; no personal data; reversible |
| 2 High | everything else |

The worst `reversibility` of any tool counts, not only the use case's own value. The test suite
checks every one of the 648 factor combinations to confirm that raising any single factor never
lowers the tier, and that the table's illustrative use cases land where the table puts them. The
tier is this tool's reading of an illustrative table. A bank's own classification governs.

## Reviewer analytics

For each reviewer, from the approval events:

- **Time to decide**, from `opened` to the decision. An item counts as short when that time is
  under `max(min_seconds_per_item, content_chars / chars_per_second)`. `OV-DWELL-SHORT` fires when
  the lower bound of the 95% Wilson interval on the short share is above 10% and there are at least
  20 timed decisions, so a handful of quick approvals on trivial items does not trip it.
- **Bursts**: approvals that fall in any `bulk_window_seconds` window holding `bulk_count` or more.
  Rejections are not counted.
- **Load**: the most decisions in any one-hour window, across every use case the person reviews,
  against the strictest `max_items_per_hour` among them.
- **No rejections**: after `n` unchanged approvals, the exact 95% upper bound on the true rejection
  rate is `1 - 0.05^(1/n)` (close to 3/n). It is reported for context, and raised to a warning only
  when another signal fired for the same person. A reviewer who never rejects may be reviewing a
  clean queue.

None of these says a person did a bad job. They say where the log cannot show that review took
place.

## Log integrity

`agentoversight chain` adds `prev` and `hash` to each event; `verify-log` finds edited events
(`AO-LOG-HASH`), deleted, inserted or reordered ones (`AO-LOG-LINK`, `AO-LOG-SEQ`) and timestamps
that go backwards. A log rewritten from some point on with new hashes still forms a valid chain,
so copy a recent `seq:hash` somewhere the agent and its operators cannot write and pass it back
with `--anchor`.

## Exit codes

`0` nothing at or above `--fail-on` (default `high`), `1` findings at or above it, `2` bad input.
Run `lint --fail-on warn` on the manifest directory in CI and a pull request that relaxes an agent's
controls, or adds a tool without limits, fails until someone looks at it.

## Limits

- The tool reads your records. If the agent framework does not log a tool call, nothing here will
  find it. Write the log at the tool gateway, not from inside the agent's own code, and keep the
  agent's credentials away from it.
- Scope checks are only as precise as the manifest. A tool listed with no limits is in scope for
  any parameters; `lint` flags that.
- `opened` has to be recorded when an item is put in front of a reviewer. Without it, review time
  cannot be measured and `OV-NO-DWELL-DATA` says so.
- The tiering and every threshold are this tool's defaults. The framework gives illustrations, not
  rules, and says examiners tailor their work to a bank's size, complexity and risk profile.
- Tested on synthetic data only.

## Documentation

- [docs/codes.md](docs/codes.md): every finding code, its framework component and trigger.
- [docs/format.md](docs/format.md): manifest schema, log events, hash chain.
- [docs/sources.md](docs/sources.md): primary sources.
- [SKILL.md](SKILL.md): agent skill for running a review.

## Development

```
pip install -e '.[dev]'
ruff check . && ruff format --check . && python scripts/check.py && mypy && pytest -q
PYTHONPATH=src python bench/run.py
```

On a 175,166-event synthetic log (50,000 payments), verifying the chain takes about 0.8 s, the
replay about 0.5 s (under 3 microseconds an event) and the reviewer analytics under 0.1 s.

## License

MIT. See [LICENSE](LICENSE).
