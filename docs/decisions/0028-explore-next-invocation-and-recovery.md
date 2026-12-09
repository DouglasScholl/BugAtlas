# ADR 0028 — `explore_next` invocation and recovery contract

- Date — 2026-12-09.
- Status — `ACCEPTED`.

## Context

`explore_next` has a typed request and one compact MCP tool. It writes an optional
observation batch and plans candidates, but its existing default also registers and
starts ready candidates tied to an authorized opportunity. That registration can occur
with observations omitted or null. Its tool annotation is already write-capable.
Observation persistence, planning and candidate registration use separate service
transactions. The five rejected Pilot 04 arguments are unavailable, so synthetic
findings cannot be assigned to those historical rejections. See [TASK-037](../agents/TASKS.md) and the [contract baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094104--imp-038-explore_next-contract-reliability).

## Problem

Make the invocation semantics and validation failures predictable without weakening
authorization, provenance, revision checks, idempotency or existing payload behavior.
Avoid public tool growth and avoid conditional JSON Schema complexity.

## Alternatives considered

1. Treat every call without observations as read-only. Rejected because current code can
   persist investigations and existing callers may rely on that default.
2. Change automatic registration to default off. Rejected for this compatibility-focused
   phase because existing valid calls would silently stop producing eligible work.
3. Add separate recommendation/detail/registration tools. Rejected because the typed
   existing workflow can express intent without expanding the public tool inventory.
4. Add conditional schema branches for the field combinations. Rejected because runtime
   validation already owns cross-field rules and IMP-035 deliberately keeps schemas flat.
5. Keep automatic registration as the default and add typed
   `register_candidates: false`. Selected: old payloads preserve behavior while new
   callers can request recommendations without registration.

## Decision and rationale

- Keep `register_candidates=true` as the default and retain the `WRITE` annotation.
- Omitted and explicit null observations both skip the observation write. A non-null
  batch must be non-empty and provide `expected_revision` and `request_id`; request IDs
  without a batch are rejected.
- If `expected_revision` is provided without a batch, compare it with the current
  revision before planning. `focus` changes planning; `remaining_budget` bounds the
  shortlist and registration count, and is not accepted with a detail request.
- Require detail in a separate request after recording observations. Detail candidates
  use a current-session ID; malformed, unknown, obsolete and unavailable states receive
  distinct diagnostics only where persisted state supports the distinction.
- Validate reference keys and known same-session IDs before mutation when possible; keep
  the service's transaction-level ownership check. Evidence-backed relationship
  provenance requires references. Uncited inference requires explicit confidence and is
  never promoted to an observation.
- When observation storage commits before a later planning or registration error, report
  the committed revision and instruct the caller to continue without resubmitting the
  batch. Do not claim full atomicity across service transactions.
- Keep persisted investigation IDs and `outcome_eligible` derived only from actual
  registered, in-progress investigations.

## Consequences and impact

Existing typed fields, request envelope and default automatic-registration behavior are
preserved. The additive boolean lets new callers avoid automatic investigation
registration. A supplied revision is no longer silently ignored in no-batch planning.
Observation detail-plus-write calls that could fail after committing are now rejected
before mutation. No authorization boundary or evidence requirement is relaxed, and no
database migration or public tool is added.

The official SDK schema capture adds 990 serialized UTF-8 bytes across the four high-level
schemas (31,063 → 32,053 B); `explore_next` adds 990 B (9,900 → 10,890 B). Conditional
construct counts are unchanged. These JSON byte measurements do not imply model-token
savings. The Pilot 04 root causes remain unknown until original versioned arguments are
available.

## References

- [TASK-037](../agents/TASKS.md)
- [MCP contract regression baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094104--imp-038-explore_next-contract-reliability)
- [Simplified workflow](../SIMPLIFIED_MCP_WORKFLOW.md#explore_next-invocation-semantics-imp-038)
- [ADR 0016 — Compact MCP exploration orchestration](0016-compact-mcp-exploration-orchestration.md)
