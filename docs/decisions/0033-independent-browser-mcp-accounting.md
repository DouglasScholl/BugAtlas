# ADR 0033: Independent browser MCP accounting

- Status: ACCEPTED
- Date: 2026-12-10
- Phase: 09.4.10.9B

## Context

Pilot 05 and the existing three-arm comparative protocol use a ceiling of 120 physical
browser MCP tool invocations per run. BugAtlas telemetry observes only BugAtlas MCP
dispatches, while agent self-reports and browser-server internals do not independently
establish the host-boundary count. The measurement must not alter browser tool behavior,
tool schemas, successful results or agent-facing responses.

## Decision

Use a standalone, benchmark-only Python STDIO proxy between the MCP host and the
downstream Playwright MCP server. It forwards protocol lines unchanged and appends
privacy-minimized event records to a separate local JSONL artifact. Keep this code out
of the BugAtlas runtime package and dependency footprint. Reconcile the append-only log
with a deterministic utility; incomplete, malformed, duplicate or persistence-failed
accounting is invalid and cannot supply a valid denominator.

The physical invocation boundary is one JSON-RPC request with method `tools/call`
received by the proxy. Initialization, `tools/list`, notifications and browser-server
internal work are not physical MCP tool calls. Repeated calls always receive separate
event IDs. Retry intent remains unknown unless the independent harness or other explicit
observable context identifies it. A timeout is recorded only for an explicitly mapped
downstream timeout code in a controlled fixture. No normal request deadline or automatic
retry is added.

Persist only a proxy event ID, allowlisted tool label, salted request-ID correlation
digest, timestamp, forwarding/completion state, safe failure category and monotonic
elapsed duration. Never persist requests, arguments, identifiers in raw form, result
bodies, URLs, browser data, prompts or downstream stderr. Accounting files stay outside
the evaluated agent workspace and evaluator-only access must be verified by the
operator's existing isolation boundary.

## Alternatives considered

| Alternative | Decision |
| --- | --- |
| Instrument BugAtlas | Rejected: BugAtlas does not own browser execution, would couple evaluation infrastructure to the product and cannot observe every other benchmark arm. |
| Host-specific event collection | Rejected as the primary counter: event coverage and semantics vary by host, are not equivalent across arms, and may depend on host telemetry or agent-visible configuration. Such sources may be corroborative only. |
| Standalone transparent STDIO proxy | Selected: observes all host-to-browser `tools/call` requests at one reproducible boundary, works equally for A/B/C, does not change BugAtlas installation or MCP capability, and can be independently reconciled. |

## Consequences and limits

The proxy can count only requests that reach its upstream boundary; it cannot claim
host-rejected calls. A missing response is unresolved unless explicit evidence shows
cancellation, downstream termination, transport failure or configured timeout. Reused
request IDs overlapping in time are not safely correlatable and invalidate those event
completions. A timeout error code must be explicitly configured from known controlled
fixture context; the proxy does not infer timeout from elapsed time.

SDK-backed synthetic calibration proves fixture behavior, not real Playwright MCP
compatibility, Codex Desktop project-config loading or browser overhead. Those checks
remain pending on the Windows operator host. The 120-call budget, thresholds, arms,
review and adjudication requirements remain as defined in the existing benchmark
protocol. Pilot 05 remains gated on all other readiness criteria.
