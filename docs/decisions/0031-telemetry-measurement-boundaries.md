# ADR 0031: Telemetry measurement boundaries and snapshots

- Status: Accepted
- Date: 2026-12-09
- Task: TASK-040 / IMP-040
- Related: [ADR 0025](0025-local-provenance-aware-telemetry.md), [telemetry contract](../TELEMETRY.md)

## Context

The Pilot 04 retrospective confirmed that `finish_exploration` returned a report
without the telemetry summary already attached to session checkpoint/report
paths. It also confirmed that rejected response sizes were null. The server's
instrumentation wraps `FastMCP.call_tool`; the official Python SDK converts a
raised tool error into its MCP error result outside that boundary. Treating the
diagnostic message length as the serialized result or wire response would claim
a measurement that the server cannot observe.

## Decision

- Build checkpoint, session report and finish-report telemetry with one shared
  summary builder. Keep the response additive and nullable, preserving session
  identity, persisted revision, provenance, availability, counts and safe reason
  codes.
- Define response snapshots as persisted events read before the current
  invocation is inserted. Label the in-flight invocation as excluded. A later
  existing checkpoint/report call or the bounded local `TelemetryStore` reads
  can reconcile persisted events; add no public MCP telemetry tool.
- Count one event per `BugAtlasMCP.call_tool` dispatch invocation. Internal
  helpers do not add events. Physical idempotent replays remain distinct; do not
  store request IDs to group them. Do not infer recovery, host/browser activity,
  tokens, costs or session attribution unavailable at the boundary.
- Measure request bytes as compact UTF-8 JSON of parsed MCP arguments and
  successful response bytes as compact UTF-8 JSON of the SDK-converted result
  object returned by `call_tool`. When dispatch raises, persist a null response
  size with `sdk_error_envelope_outside_dispatch_boundary`; never estimate the
  diagnostic or transport size.
- Keep measurement source and availability explicit. A session with no retained
  telemetry events is unavailable, not measured zero. Retain separate measured
  and unavailable size counts and bounded response-size reason counts.
- Keep telemetry best-effort. Summary enrichment and event persistence cannot
  reverse or relabel a committed session operation. Add only an additive SQLite
  column; legacy null response sizes receive a neutral
  `legacy_unavailable_reason` because their original reason was not persisted.

## Consequences

- Checkpoint, report and finish summaries have the same fields and pre-current
  snapshot semantics. A finish response excludes the current finish event; the
  next read sees it as persisted.
- Rejected calls remain counted even though their SDK-generated error envelope
  is unavailable for byte measurement. Compact diagnostic JSON, serialized
  result payload and MCP transport bytes remain separate concepts.
- Existing event rows and report/session schemas remain readable. Event readers
  receive one additive safe reason field. No raw request or response content is
  stored.
- Synthetic STDIO reconciliation confirms the supported boundary only. It does
  not establish real client compatibility, an exploratory benchmark, or
  performance improvement.

## Alternatives considered

- Attach summary logic in each wrapper: rejected because semantics and failure
  handling could drift again.
- Count an uncommitted current-call event in the response: rejected because the
  event write happens only after the result returns and would create circular
  accounting.
- Serialize the error text or estimate the SDK envelope: rejected because the
  actual result is built outside the supported boundary and these sizes would
  have a different definition.
- Add a telemetry MCP tool or transport hook: rejected as unnecessary public
  surface and instrumentation overhead for bounded reconciliation.
