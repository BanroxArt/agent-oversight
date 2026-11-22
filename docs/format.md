# Manifest and log format

## Manifest (TOML, one file per use case and version)

```toml
schema = "agentoversight/1"

[use_case]
id = "ap-payment-agent"           # stable across versions
version = "2"
effective = "2026-11-16T00:00:00Z" # events from this instant on are judged against this version
owner_team = "payments-ops"
accountable = "role:head-of-payments"
purpose = "Pay invoices already approved in the AP ledger to the vendor account on file."
not_for = ["adding or changing vendor bank details"]
provenance = "vendor-hosted"       # in-house | fine-tuned | vendor-hosted
provider = "model-provider-a"      # for concentration across use cases
credentials = ["svc-ap-agent"]     # non-human identities the agent acts under

[risk]                             # section 3.1 factors
decision = "action"                # inform | decide | action
reversibility = "hard"             # reversible | hard | irreversible
impact = "high"                    # low | moderate | high
autonomy = "on-the-loop"           # in-the-loop | on-the-loop | autonomous
data_sensitivity = "confidential"  # none | internal | confidential | personal
explainability = "partial"         # traceable | partial | opaque
customer_facing = false
declared_tier = 1                  # optional; compared with the computed tier

[invokers]
principals = ["svc:ap-scheduler"]  # who or what may start a session

[data]
sources = ["vendor_master", "invoice_ledger"]

[[tools]]
name = "pay_ach"
review = "none"                    # before = a person approves each call first
rate_per_hour = 40                 # optional sliding one-hour limit
reversibility = "hard"             # optional; the worst tool value raises the case
limits = [                         # every limit must hold, or the call is out of scope
  { field = "amount", op = "<=", value = 25000 },
  { field = "payee_source", op = "==", value = "vendor_master" },
]

[[escalate]]                       # calls that need approval even when review = "none"
id = "ach-over-10k"
tool = "pay_ach"
when = [{ field = "amount", op = ">", value = 10000 }]

[[suspend_on]]                     # these findings should be followed by a suspend event
id = "out-of-scope"
codes = ["AO-SCOPE-TOOL", "AO-SCOPE-DATA"]

[oversight]
independent = true                 # reviewers must not sit in owner_team
min_seconds_per_item = 20
chars_per_second = 25              # reading speed used with content_chars
max_items_per_hour = 45            # per reviewer, across every use case they review
bulk_window_seconds = 10
bulk_count = 4
reviewers = [{ id = "rev-ana", team = "treasury-control" }]

[resilience]
kill_switch = "revoke svc-ap-agent token at the payments gateway (runbook PAY-17)"
fallback = "manual AP payment queue"
halt_within_seconds = 60
```

Condition operators: `<`, `<=`, `>`, `>=` (numbers, compared as decimals; a string that parses
as a number counts, a boolean never does), `==`, `!=`, `in`, `not_in`, `matches` (Python regular
expression, full match), `present`, `absent`. `field` is a dotted path into the call's `params`. A
missing field fails every comparison and passes only `absent`, so a malformed call fails a limit
instead of passing it.

## Log (JSON Lines)

Every event has `seq` (integer, +1 each line), `ts` (ISO 8601 with an offset), `type` and
`use_case`. Optional `prev` and `hash` make it a chain (see below).

| type | fields read |
|---|---|
| `invoke` | `principal`, `session` |
| `data_access` | `source`, `session` |
| `tool_call` | `action`, `tool`, `params`, `status` (`proposed`, `executed`, `blocked`, `failed`; default `executed`), `principal` or `session` |
| `approval` | `action`, `reviewer`, `decision` (`approve`, `modify`, `reject`), `opened`, `params_sha256`, `content_chars` |
| `override` | `action`, `by`, `reason` |
| `change` | `what` (`model`, `prompt`, `tool`, `permission`, `config`, `provider`, `data`), `to`, `approval_ref`, `test_ref` |
| `suspend` | `by`, `reason` |
| `resume` | `by`, `approval_ref` |
| `output` | `session`, `chars`, `sha256` (store a digest, not the text, if the text holds customer data) |
| `incident` | free-form |

`params_sha256` on an approval is SHA-256 of the approved parameters as canonical JSON (keys
sorted, separators `,` and `:`, UTF-8). `agentoversight.events.params_digest` computes it. An
approval with the digest binds the reviewer to those exact parameters; the replay compares it with
the parameters that ran.

## Hash chain

`hash` is SHA-256 of the event's canonical JSON with the `hash` key removed (so `prev` is covered).
`prev` is the previous event's `hash`; the first event uses 64 zeros. `agentoversight chain` adds
both fields to an existing log and prints the last hash on stderr.

The chain shows edits, deletions, insertions and reordering. It cannot show a log rewritten from
some point onward with fresh hashes. Against that, copy a recent `seq` and `hash` somewhere the
agent and its operators cannot write, and pass it back as `--anchor SEQ:HASH`.
