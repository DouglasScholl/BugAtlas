# ADR 0027 — Explicit scoped functional condition discovery

- Status: Accepted for Phase 09.4.10.3 implementation; pending independent review.
- Date: 2026-12-09.
- Task: TASK-036 / IMP-036.

## Context

Pilot 04 persisted an opportunity whose target, component and operation matched its
authorization, but whose non-null functional condition was not present in the target's
condition allowlist. `SessionScope.permits` correctly rejected it: an empty condition list
means no condition-bearing surface is authorized. Component discovery does not imply
condition discovery. The opportunity therefore could not enter ordinary planning despite
the operator intending to explore the functional behavior.

The model keeps separate typed concepts: `scope.environment` is a human-readable
environment designation; target, operation, discovery policy and exclusions form the
structured authorization boundary; `Surface.condition` describes a functional test
condition; `Surface.state` records an observed application state; candidate preconditions
are planning prerequisites; variations describe proposed controlled cases. Observations
record evidence, not permissions.

## Alternatives considered

1. Keep only explicit condition allowlists and require an operator scope update for each
   newly observed condition. This is precise, but reproduces the Pilot 04 limitation for
   ordinary variations the operator already intended to discover.
2. Treat an empty list or all observations as condition discovery. Rejected: it silently
   changes legacy authorization and makes discovery unrestricted by default.
3. Add discovery per target with separate `discover_conditions`, default false, bounded by
   that target's existing components and operations, and subordinate to structured
   exclusions. Selected: this is explicit and additive, preserves the old default and does
   not widen target or operation scope.
4. Require a new public MCP tool or a new database table for discovery proposals. Rejected:
   existing typed scope, observation, opportunity and candidate records can carry the
   policy and evidence without a new tool or relational migration.

## Decision

Add target-level `discover_conditions: bool = false`, independently from
`discover_components`. With the flag enabled, BugAtlas may record and plan an observed
non-null functional condition only when its target is already authorized, its component
is explicitly listed or component discovery is separately enabled, its operation is
explicitly listed, and no target, operation or condition exclusion applies. An explicitly
allowlisted condition remains permitted with discovery disabled. `condition=None` keeps
its prior behavior. A discovered condition can be made into a planning surface directly
from qualifying same-session `observed` or `stated_requirement` records; it does not need
an authorization update or an unrelated context update. The planner still validates the
same target/component/operation tuple against fixed scope and exclusions.

Observations cannot authorize a target, component, operation, privilege, environment, or
execution. Discovered conditions are eligible for normal planning only after ordinary
grounding, oracle, lifecycle and budget checks pass. Explicit exclusions take precedence
over the policy. Ambiguous and contradictory request authorization remains rejected before
session persistence.

Add a safe `authorization_diagnostic` to out-of-scope opportunities, identifying the first
relevant reason: target, component, operation, condition, explicit exclusion, disabled
discovery, or ambiguous authorization. It returns codes only, never the rejected label or
other sensitive input.

## Authorization manifest and compatibility

The authorization digest includes `discover_conditions=true`. Its false value is
semantically identical to the historical absence and is omitted from digest canonicalization,
so existing v1.0 manifests remain valid and unchanged. New SQLite JSON documents include
the defaulted field on normal serialization, but no schema-version or table migration is
needed. Checkpoint, context updates, resume, handoff, import and export use the same scope
model and retain the setting. Historical manifests are not backfilled or rewritten;
legacy empty condition lists remain closed unless an explicitly new request grants the
policy.

## Limits and consequences

The policy does not interpret natural-language condition labels as a security boundary.
Open-vocabulary labels cannot reliably prove that a condition is ordinary rather than a
role, privilege or environment change. BugAtlas can enforce the structured target,
component, operation and exclusion boundaries and does not execute browser actions. An
operator must separately authorize any variation that needs another privilege, operation,
target or environment and encode prohibitions structurally. The manifest digest identifies
recorded content; it does not prove who approved it or enforce an external client.

The MCP schema grows by one optional per-target boolean and a compact opportunity reason
field. No tool is added. IMP-035's reusable schema definitions and single typed workflow
envelope remain intact.

## Evidence

See the [condition-discovery contract](../EXPLORATION_LIFECYCLE.md), [session
authorization semantics](../SESSIONS.md#lifecycle-and-investigation-records), and the
TASK-036 regressions for legacy scopes, explicit conditions, discovery, exclusions,
normalization, digest stability, SQLite recovery and official MCP STDIO.
