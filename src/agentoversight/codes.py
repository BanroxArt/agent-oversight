"""Every finding code, with the framework component it gives evidence for.

A component of "-" marks a check of our own that the framework does not mention.
docs/codes.md is checked against this table by the test suite.
"""

from __future__ import annotations

CODES: dict[str, tuple[str, str]] = {
    # manifest lint
    "AO-M-NO-INVOKERS": ("2.1", "No principals listed, so an unauthorized invocation cannot be detected."),
    "AO-M-NO-DATA": ("2.1", "No permitted data sources listed."),
    "AO-M-NO-NOT-FOR": ("2.1", "The manifest does not say what the system is not for."),
    "AO-M-NO-TOOLS": ("2.1", "An acting use case lists no tools."),
    "AO-M-NO-ACCOUNTABLE": ("2.4", "No accountable executive or role named."),
    "AO-M-TOOL-UNBOUNDED": ("2.1", "A tool runs without prior review and without any parameter limit."),
    "AO-M-NO-RATE": ("2.10", "An unreviewed tool in Tier 1 or 2 has no rate limit."),
    "AO-M-TIER-MISSING": ("2.2", "No declared tier to compare with the computed one."),
    "AO-M-TIER-UNDERSTATED": ("2.2", "Declared tier is lower risk than the factors support."),
    "AO-M-REVERSIBILITY-UNDERSTATED": ("2.2", "A tool is less reversible than the use case says."),
    "AO-M-AUTONOMY-MISMATCH": ("2.3", "Declared human-in-the-loop, but a tool runs without prior review."),
    "AO-M-NO-REVIEWERS": ("2.3", "Review is required somewhere but no reviewers are named."),
    "AO-M-REVIEWER-NOT-INDEPENDENT": (
        "2.3",
        "Independent review declared, but a reviewer sits in the owner team.",
    ),
    "AO-M-NO-KILL-SWITCH": ("2.10", "Tier 1 or 2 without a named kill switch."),
    "AO-M-NO-FALLBACK": ("2.10", "Tier 1 or 2 without a named fallback process."),
    "AO-M-NO-HALT-TARGET": ("2.10", "Tier 1 or 2 without a target time to halt after suspension."),
    "AO-M-NO-SUSPEND-RULES": ("2.10", "Tier 1 or 2 without any finding that triggers suspension."),
    "AO-M-ESCALATION-UNKNOWN-TOOL": ("2.1", "An escalation names a tool the manifest does not list."),
    "AO-M-SUSPEND-UNKNOWN-CODE": ("2.10", "A suspension rule names a finding code this tool never emits."),
    "AO-M-CHANGE": (
        "2.4",
        "What changed between two versions of a use case (tools, data, invokers, autonomy).",
    ),
    # inventory
    "AO-INV-SHARED-CREDENTIAL": ("2.11", "Several use cases run under one credential."),
    "AO-INV-SHARED-PROVIDER": ("2.2", "Several use cases depend on one provider."),
    "AO-INV-SHARED-DATA": ("2.2", "Several use cases read one data source."),
    # log integrity
    "AO-LOG-UNCHAINED": ("2.14", "The log has no hash chain."),
    "AO-LOG-PARTIAL-CHAIN": ("2.14", "Only part of the log is chained."),
    "AO-LOG-SEQ": ("2.14", "Sequence numbers skip or repeat."),
    "AO-LOG-TIME": ("2.14", "Timestamps go backwards."),
    "AO-LOG-HASH": ("2.14", "An event was edited after it was written."),
    "AO-LOG-LINK": ("2.14", "An event was deleted, inserted or moved."),
    "AO-LOG-ANCHOR": ("2.14", "The log no longer matches a hash kept outside it."),
    # replay: scope
    "AO-NO-MANIFEST": ("2.1", "Activity for a use case with no manifest in effect at that time."),
    "AO-SCOPE-INVOKER": ("2.1", "Invoked by a principal the manifest does not list."),
    "AO-SCOPE-DATA": ("2.1", "Read a data source the manifest does not list."),
    "AO-SCOPE-TOOL": ("2.1", "Called a tool the manifest does not list."),
    "AO-SCOPE-PARAM": ("2.1", "Called a listed tool with parameters outside its limits."),
    "AO-SCOPE-RATE": ("2.10", "More calls of a tool in an hour than its rate limit."),
    # replay: review
    "AO-REVIEW-MISSING": ("2.3", "Executed an action that needed prior approval, without one."),
    "AO-REVIEW-AFTER": ("2.3", "The approval is time-stamped after the action ran."),
    "AO-REVIEW-REJECTED": ("2.3", "Executed an action a reviewer rejected."),
    "AO-REVIEW-PARAMS-CHANGED": ("2.3", "Executed parameters differ from the ones approved."),
    "AO-REVIEW-UNBOUND": (
        "2.3",
        "Approval of a non-reversible action does not name the parameters approved.",
    ),
    # Our own check. The framework never mentions self-approval.
    "AO-REVIEW-SELF": ("-", "The approver is the principal that invoked the agent."),
    "AO-REVIEW-UNLISTED": ("2.3", "The approver is not a listed reviewer."),
    "AO-REVIEW-NOT-INDEPENDENT": ("2.3", "Independent review declared, approver sits in the owner team."),
    "AO-ESCALATION-MISSED": ("2.1", "An escalation trigger matched and the action ran without approval."),
    "AO-OVERRIDE-NO-REASON": ("2.3", "An override was logged without a reason."),
    # replay: change and resilience
    "AO-CHANGE-UNLINKED": (
        "2.14",
        "A model, prompt, tool or permission change has no approval or test reference.",
    ),
    "AO-CHANGE-UNTESTED-ACTIONS": ("2.12", "Actions ran under a configuration that no test record covers."),
    "AO-SUSPEND-IGNORED": ("2.10", "The agent acted while suspended."),
    "AO-HALT-LATE": ("2.10", "The last action after a suspension came later than the halt target."),
    "AO-SUSPEND-NOT-TRIGGERED": (
        "2.10",
        "A finding named in a suspension rule was not followed by a suspension.",
    ),
    "AO-RESUME-UNAPPROVED": ("2.10", "Resumed after suspension without an approval reference."),
    "AO-EVENT-UNKNOWN": ("2.14", "Event type this tool does not know."),
    # oversight analytics
    "OV-DWELL-SHORT": ("2.3", "Many approvals faster than the time needed to read the item."),
    "OV-BULK": ("2.3", "Bursts of approvals seconds apart."),
    "OV-OVER-CAPACITY": ("2.3", "More items in an hour than one reviewer is set to handle."),
    "OV-NO-REJECTS": ("2.3", "A reviewer has approved everything over enough items to expect a rejection."),
    "OV-NO-DWELL-DATA": (
        "2.3",
        "Approvals carry no time the item was opened, so review time cannot be measured.",
    ),
}
