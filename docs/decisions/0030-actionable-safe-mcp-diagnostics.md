# ADR 0030: Actionable and safe MCP diagnostics

- Status: Accepted for Phase 09.4.10.6 implementation; pending independent review.
- Date: 2026-12-09.
- Task: TASK-039 / IMP-039.

## Context

The existing four-tool MCP workflow translated Pydantic and domain failures through
several adapters. Sanitized content restrictions were enforced, but a known rejected URL
could be presented as a generic type/contract mismatch. Several cross-field, authorization,
candidate, evidence, revision and lifecycle failures had useful domain codes or safe
guidance in some paths and generic responses in others. MCP clients need enough information
to correct data or recover without seeing rejected values or mistaking an uncertain write
for a no-op.

Pilot 04's rejected argument payloads were not retained. The retrospective supports the
contract audit, but it cannot identify which exact validation caused each historical
rejection. No historical database is needed or accessed to address the contract gaps.

## Alternatives

1. Keep plain exception strings and improve each adapter independently. Rejected because
   semantics would drift between high-level tools and session services, and raw exception
   text is difficult to audit for disclosure.
2. Add a new diagnostic MCP tool or a second response envelope. Rejected because the
   caller already receives the failure at the relevant tool boundary; a new tool would
   add a round trip and duplicate the existing error format.
3. Add a shared translator with fixed safe mappings, retaining the current transport and
   envelope fields. Selected to keep behavior consistent and make codes, field paths,
   constraints and recovery guidance directly consumable.

## Decision

Use a shared diagnostic translator for Pydantic validation and session-domain errors.
Retain the existing MCP error transport and envelope keys. Add one compact `details`
entry per actionable failure with stable `code`, `field`, `reason`, `expected` and
`suggestion`; include retryability and state-change metadata when known. Include committed
and current revisions for conflicts when the service can establish them. Partial commits
continue through the existing IMP-037/038 responses rather than claiming the write did
not happen.

Sanitized text exceptions expose a fixed category only. Diagnostics use predefined safe
text, trusted schema constraints and safe field paths. They do not echo validation input,
arbitrary exception strings or rejected secret values. Validation protections and
authorization exclusions remain unchanged. Authorization ambiguity requires explicit
operator resolution. Revision conflicts require refresh and reconciliation; exact
idempotent replay is recommended only for an uncertain, unchanged request.

## Consequences and limits

- Existing tool names, input schemas and error transport stay compatible; consumers that
  use `message` retain a concise safe message while structured consumers can use
  `details`.
- Error details are bounded and omit full request/schema repetition and stack traces.
- Validation rejected before writes reports `state_changed: false`. Domain failures only
  report that value where transaction semantics establish it. Existing partial-write
  diagnostics remain authoritative.
- The regression uses fictional data, temporary SQLite and official MCP SDK STDIO. The
  scripted correction journey is not an autonomous agent evaluation, and the historical
  causes of Pilot 04 calls remain unknown.
- Schema sizes remain unchanged. Rejected-response telemetry and broad success payload
  optimization remain IMP-040 and IMP-041.

See [diagnostic contract and measurements](../MCP_DIAGNOSTICS.md) and the [TASK-039
checkpoint](../agents/CHECKPOINTS.md#task-039--actionable-and-safe-mcp-diagnostics-checkpoint).
