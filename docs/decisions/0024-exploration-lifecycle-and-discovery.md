# Exploration lifecycle and discovery guidance

- Status: Accepted for Phase 09.4.8.4 implementation; pending independent review.
- Date: 2026-12-08.
- Phase: 09.4.8.4 / IMP-032 and IMP-034.

## Context

Registered opportunities describe recorded coverage, not the full application. An empty
or completed registered-work set previously allowed an ambiguous `stop` recommendation.
Agents also had no compact high-level way to discover stable observation IDs for
relationships spanning separate batches.

## Decisions

1. Add a lifecycle assessment to existing checkpoints. Keep session completion,
   investigation resolution, registered-opportunity exhaustion, discovery authorization,
   known gaps, uncertainty, budget status and termination reason separate. Product-wide
   exploration completion is never inferred.
2. Integrate deterministic discovery cues with the existing adaptive planner and four
   high-level MCP tools. Discovery guidance leads to observation and mapping within the
   recorded scope; it does not create features, requirements or authorization.
3. Return a bounded set of recent stable observation references from `explore_next`.
   Later relationships may reference an earlier same-session ID without resending the
   observation. Existing transactional validation rejects foreign/nonexistent IDs.
4. Allow early completion. Require explicit unresolved-work acknowledgment for known
   investigations, gaps and questions; possible unknown functionality alone is not a
   blocker.
5. Preserve existing lifecycle states, coverage denominators, authorization manifests,
   request envelopes and legacy data. Do not add browser telemetry, direct browser
   integration, an external model dependency, catalog content or a new planner.

## Consequences

Checkpoint and finish payloads grow additively. Reports now state uncertainty directly,
and a completed session may retain acknowledged gaps. Unknown interaction limits remain
unknown; BugAtlas does not observe browser calls. Scripted validation measures contract
behavior and resource use, not real agent performance.

## Evidence

See [lifecycle contract](../EXPLORATION_LIFECYCLE.md), the official-SDK STDIO tests and
the Phase 09.4.8.4 record in [TASKS](../agents/TASKS.md#task-030--exploration-lifecycle).
