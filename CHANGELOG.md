# Changelog

## 0.1.0 (2026-11-22)

- Manifests: purpose, not-for, invokers, data sources, tools with parameter limits and rate limits,
  escalation and suspension triggers, reviewers, kill switch, fallback, halt target. Versioned by
  effective time.
- `tier`: composite tier from the framework's section 3 factors, with the reasons and blockers.
- `lint`: boundary gaps, tier understated, autonomy mismatch, missing resilience controls, version
  diffs with relaxed controls, shared credentials, providers and data across use cases.
- `replay`: scope, review timing and parameter binding, self-approval (our own check, not from the
  framework), reviewer independence,
  escalations, rate limits, suspension and halt timing, suspension triggers, resume approval,
  change control and actions under untested changes.
- `oversight`: time to decide against reading time with Wilson intervals, bursts, hourly load
  across use cases, zero-rejection upper bound.
- `chain`, `verify-log`: hash chain over the log, external anchors.
- `reconstruct`, `verify-pack`: hashed evidence pack for one action.
