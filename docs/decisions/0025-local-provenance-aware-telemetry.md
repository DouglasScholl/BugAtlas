# ADR 0025: Local provenance-aware telemetry

- Status: Accepted
- Date: 2026-12-08
- Task: TASK-032 / IMP-033

## Context

The benchmark and session contracts contain several values that used to be
reported together despite having different observers. BugAtlas can observe
requests at its MCP dispatch boundary, but it cannot observe browser calls,
host failures before dispatch, model tokens, or agent reasoning. Investigation
`interactions` already has a historical agent-reported meaning and must not be
reinterpreted as a browser or MCP counter.

## Decision

Record server-observed BugAtlas call metadata in a separate local SQLite file
with fixed safe categories, validated optional session associations, bounded
retention, and no payload storage. Keep explicit host/agent reports in separate
rows carrying benchmark-compatible measurement status and provenance. Add
optional compact server-observed summaries to MCP checkpoint/report responses.
Telemetry errors are best-effort: they are reported as degraded metadata and do
not stop tool execution or change exploration/authorization state.

## Consequences

- Physical requests, rejected requests, retries and idempotent replays are each
  counted as observed calls. Logical session mutations continue to use the
  existing idempotency rules.
- Calls that do not identify an existing session remain unattributed. A
  successful creation can be associated after the session is persisted.
- Arguments and response content are not persisted. Only byte counts, timings,
  outcome categories, safe tool names, timestamps and validated session IDs are
  retained.
- External browser, network, console, recovery, interaction and model-cost
  metrics remain explicitly reported or unavailable. No unobserved activity is
  inferred, and historical benchmark records are not rewritten.
- The database is local and bounded but is not an access-control service or an
  Inspector API endpoint. A future Inspector may use the read-only Python
  summary/event/measurement methods; no UI is part of this decision.

## Alternatives considered

- Reusing the session database would couple observability failure and retention
  to revisioned authorization/session transactions.
- Logging full tool requests or responses would expose private arguments and
  application content unnecessarily.
- Browser proxies, direct Playwright integration, remote monitoring and model
  token dependencies exceed the available observation boundary and current
  phase constraints.
