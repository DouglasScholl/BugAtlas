# ADR 0016 — Compact MCP exploration orchestration

- Status: ACCEPTED
- Date: 2026-12-07
- Task: [TASK-017](../agents/TASKS.md#task-017--simplified-mcp-exploration-workflow)

## Context

The session, observation, retrieval, invariant and hypothesis services already provide
the underlying domain rules. Pilot agents still needed many separate MCP calls to
create and activate sessions, register findings, update results, recover detail and
finalize. The planner's median serialized response was approximately 16.5 KB.

## Decision

Expose four additive MCP tools: `start_exploration`, `explore_next`, `record_outcomes`
and `finish_exploration`. They orchestrate existing services rather than duplicate
their business logic. Inputs accept human-readable terminology, but authorization
requires explicit user-approved scope and is never inferred from a missing field.
Internal target IDs and catalog metadata are resolved server-side where unambiguous.

Writes use the session's revision and idempotency receipts. Outcome batches validate and
persist atomically in one transaction and revision. A blocked investigation retains
partial evidence and remains unresolved. A passed result only records the reported
variations. Candidate details and paged reports remain recoverable; compact output does
not silently claim to be a complete detailed report.

## Consequences

Ordinary exploration can use fewer administrative round trips and compact candidate
summaries. Existing low-level tools stay available for advanced controls. Generated
candidates are registered only when their cited observation maps to an already
authorized opportunity; ambiguous plans remain suggestions. The server stays
independent of browser execution and external LLM services.

## Validation and limits

The official MCP SDK STDIO integration exercises start, restart recovery, planning,
candidate detail, scope rejection, revision conflict, batch rollback and replay,
blocked/finished outcomes and final reporting. Scripted MCP byte/call measurements are
recorded in [the workflow evaluation](../SIMPLIFIED_MCP_WORKFLOW.md). Scripted counts
are not claims about autonomous agent behavior or tokenizer savings.
