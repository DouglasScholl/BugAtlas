# ADR 0015 — Observation-driven invariant and hypothesis planner

- Status — ACCEPTED for Phase 09.4.6.3 implementation
- Date — 2026-12-07

## Context

PR #18 integrated session-scoped observations, relationships, structured input dimensions, provenance and stable references. The existing catalog hypothesis engine generates from authored rules but does not consume those records. The next phase needs concrete experiments from observations without changing the catalog generator's behavior or assuming every invariant applies.

## Decision

Add a pure invariant registry and bounded variation planner, then compose their candidates with the existing catalog output in a reusable Python service. Keep catalog `Hypothesis` results intact, return a common investigation envelope with stable references, and expose no new MCP tools in this phase. Make a revision-consistent observation snapshot containing the session charter and scope so candidate generation cannot widen authorization. Check each cited session observation against its target's component and operation scope, and drop relationships with out-of-scope citations.

Classify candidates as ready, conditional, context discovery or inapplicable. Keep requirement-backed oracles distinct from observed relationships and exploratory comparisons. Require explicit idempotency wording before treating repetition as an invariant. Require safe interruption authorization and a recovery rule before suggesting an interruption test. Unknown constraints remain assumptions or discovery needs.

Bound variation sets, candidate output and serialized size. Use stable deduplication and ranking signals with no probability interpretation. Evaluate using separate development and held-out fictional fixtures and retain the previous catalog engine as the baseline.

## Consequences

Catalog misses can yield grounded exploratory or context-discovery candidates. Existing catalog generation and MCP inventory remain compatible. The session helper supplies fixed authorization and session revision alongside candidates. Offline fixture performance measures structural behavior only; it does not establish field usefulness or defect discovery improvement.

See the [planner contract and evaluation](../HYPOTHESIS_PLANNER.md), [observations](../OBSERVATIONS.md), and [Phase 09.4.6.2 decision](0014-observation-relationship-engine.md).
