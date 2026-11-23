# Finding codes

Every code the tool can emit, the component of the OCC framework (Bulletin 2026-54) it gives evidence for, and what triggers it. Severities are this tool's defaults: `high` is a control that did not work or cannot be shown to exist, `warn` is a gap a reviewer should look at, `info` is context.

The framework is an examiner resource and says banks are not expected to use it to assess themselves. These codes are engineering checks on your own records. They are not a reading of what an examiner will conclude.

A component of "None" marks a check of our own that the framework does not mention. `AO-REVIEW-SELF` is one: the framework never mentions self-approval. Its nearest point is 2.3, "Where appropriate, the reviewer may be separate from the team that developed or owns the system," which `AO-M-REVIEWER-NOT-INDEPENDENT` and `AO-REVIEW-NOT-INDEPENDENT` cover.

## Manifest checks (`lint`)

| Code | Component | Trigger |
|---|---|---|
| `AO-M-NO-INVOKERS` | 2.1 Defined Purpose and Permitted Use | No principals listed, so an unauthorized invocation cannot be detected. |
| `AO-M-NO-DATA` | 2.1 Defined Purpose and Permitted Use | No permitted data sources listed. |
| `AO-M-NO-NOT-FOR` | 2.1 Defined Purpose and Permitted Use | The manifest does not say what the system is not for. |
| `AO-M-NO-TOOLS` | 2.1 Defined Purpose and Permitted Use | An acting use case lists no tools. |
| `AO-M-NO-ACCOUNTABLE` | 2.4 Governance & Accountability | No accountable executive or role named. |
| `AO-M-TOOL-UNBOUNDED` | 2.1 Defined Purpose and Permitted Use | A tool runs without prior review and without any parameter limit. |
| `AO-M-NO-RATE` | 2.10 Operational Resilience | An unreviewed tool in Tier 1 or 2 has no rate limit. |
| `AO-M-TIER-MISSING` | 2.2 Risk Classification | No declared tier to compare with the computed one. |
| `AO-M-TIER-UNDERSTATED` | 2.2 Risk Classification | Declared tier is lower risk than the factors support. |
| `AO-M-REVERSIBILITY-UNDERSTATED` | 2.2 Risk Classification | A tool is less reversible than the use case says. |
| `AO-M-AUTONOMY-MISMATCH` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Declared human-in-the-loop, but a tool runs without prior review. |
| `AO-M-NO-REVIEWERS` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Review is required somewhere but no reviewers are named. |
| `AO-M-REVIEWER-NOT-INDEPENDENT` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Independent review declared, but a reviewer sits in the owner team. |
| `AO-M-NO-KILL-SWITCH` | 2.10 Operational Resilience | Tier 1 or 2 without a named kill switch. |
| `AO-M-NO-FALLBACK` | 2.10 Operational Resilience | Tier 1 or 2 without a named fallback process. |
| `AO-M-NO-HALT-TARGET` | 2.10 Operational Resilience | Tier 1 or 2 without a target time to halt after suspension. |
| `AO-M-NO-SUSPEND-RULES` | 2.10 Operational Resilience | Tier 1 or 2 without any finding that triggers suspension. |
| `AO-M-ESCALATION-UNKNOWN-TOOL` | 2.1 Defined Purpose and Permitted Use | An escalation names a tool the manifest does not list. |
| `AO-M-SUSPEND-UNKNOWN-CODE` | 2.10 Operational Resilience | A suspension rule names a finding code this tool never emits. |
| `AO-M-CHANGE` | 2.4 Governance & Accountability | What changed between two versions of a use case (tools, data, invokers, autonomy). |

## Shared exposure (`lint`)

| Code | Component | Trigger |
|---|---|---|
| `AO-INV-SHARED-CREDENTIAL` | 2.11 Cybersecurity | Several use cases run under one credential. |
| `AO-INV-SHARED-PROVIDER` | 2.2 Risk Classification | Several use cases depend on one provider. |
| `AO-INV-SHARED-DATA` | 2.2 Risk Classification | Several use cases read one data source. |

## Log integrity (`replay`, `verify-log`)

| Code | Component | Trigger |
|---|---|---|
| `AO-LOG-UNCHAINED` | 2.14 Documentation & Auditability | The log has no hash chain. |
| `AO-LOG-PARTIAL-CHAIN` | 2.14 Documentation & Auditability | Only part of the log is chained. |
| `AO-LOG-SEQ` | 2.14 Documentation & Auditability | Sequence numbers skip or repeat. |
| `AO-LOG-TIME` | 2.14 Documentation & Auditability | Timestamps go backwards. |
| `AO-LOG-HASH` | 2.14 Documentation & Auditability | An event was edited after it was written. |
| `AO-LOG-LINK` | 2.14 Documentation & Auditability | An event was deleted, inserted or moved. |
| `AO-LOG-ANCHOR` | 2.14 Documentation & Auditability | The log no longer matches a hash kept outside it. |

## Replay (`replay`)

| Code | Component | Trigger |
|---|---|---|
| `AO-NO-MANIFEST` | 2.1 Defined Purpose and Permitted Use | Activity for a use case with no manifest in effect at that time. |
| `AO-SCOPE-INVOKER` | 2.1 Defined Purpose and Permitted Use | Invoked by a principal the manifest does not list. |
| `AO-SCOPE-DATA` | 2.1 Defined Purpose and Permitted Use | Read a data source the manifest does not list. |
| `AO-SCOPE-TOOL` | 2.1 Defined Purpose and Permitted Use | Called a tool the manifest does not list. |
| `AO-SCOPE-PARAM` | 2.1 Defined Purpose and Permitted Use | Called a listed tool with parameters outside its limits. |
| `AO-SCOPE-RATE` | 2.10 Operational Resilience | More calls of a tool in an hour than its rate limit. |
| `AO-REVIEW-MISSING` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Executed an action that needed prior approval, without one. |
| `AO-REVIEW-AFTER` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | The approval is time-stamped after the action ran. |
| `AO-REVIEW-REJECTED` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Executed an action a reviewer rejected. |
| `AO-REVIEW-PARAMS-CHANGED` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Executed parameters differ from the ones approved. |
| `AO-REVIEW-UNBOUND` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Approval of a non-reversible action does not name the parameters approved. |
| `AO-REVIEW-SELF` | None (this tool's own check) | The approver is the principal that invoked the agent. |
| `AO-REVIEW-UNLISTED` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | The approver is not a listed reviewer. |
| `AO-REVIEW-NOT-INDEPENDENT` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Independent review declared, approver sits in the owner team. |
| `AO-ESCALATION-MISSED` | 2.1 Defined Purpose and Permitted Use | An escalation trigger matched and the action ran without approval. |
| `AO-OVERRIDE-NO-REASON` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | An override was logged without a reason. |
| `AO-CHANGE-UNLINKED` | 2.14 Documentation & Auditability | A model, prompt, tool or permission change has no approval or test reference. |
| `AO-CHANGE-UNTESTED-ACTIONS` | 2.12 Performance Monitoring | Actions ran under a configuration that no test record covers. |
| `AO-SUSPEND-IGNORED` | 2.10 Operational Resilience | The agent acted while suspended. |
| `AO-HALT-LATE` | 2.10 Operational Resilience | The last action after a suspension came later than the halt target. |
| `AO-SUSPEND-NOT-TRIGGERED` | 2.10 Operational Resilience | A finding named in a suspension rule was not followed by a suspension. |
| `AO-RESUME-UNAPPROVED` | 2.10 Operational Resilience | Resumed after suspension without an approval reference. |
| `AO-EVENT-UNKNOWN` | 2.14 Documentation & Auditability | Event type this tool does not know. |

## Reviewer analytics (`replay`, `oversight`)

| Code | Component | Trigger |
|---|---|---|
| `OV-DWELL-SHORT` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Many approvals faster than the time needed to read the item. |
| `OV-BULK` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Bursts of approvals seconds apart. |
| `OV-OVER-CAPACITY` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | More items in an hour than one reviewer is set to handle. |
| `OV-NO-REJECTS` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | A reviewer has approved everything over enough items to expect a rejection. |
| `OV-NO-DWELL-DATA` | 2.3 Human-in-the-Loop and Human-on-the-Loop Controls | Approvals carry no time the item was opened, so review time cannot be measured. |
