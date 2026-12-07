# ADR 0020 — Keep benchmark evaluation local and review-driven

- Status: ACCEPTED
- Date: 2026-12-07
- Deciders: BugAtlas maintainers
- Related: TASK-022, [benchmark procedure](../../benchmark/README.md), [ADR 0019](0019-benchmark-preparation-contracts.md)

## Context

The Phase 09.5-P1 contracts represent run conditions, evidence, claims, frozen truth,
adjudication and results. Per-run evaluation needs deterministic calculations and must
not infer defect truth. The v1 result shape also omits some required descriptive metrics
and calculation provenance.

## Decision

Keep the evaluator and operator CLI under `benchmark/`, outside installed BugAtlas
runtime modules and MCP inventory. Reuse the v1 input schemas and cross-record validator.
Add a versioned v1.1 result extension for missing metric and provenance fields and a
separate versioned reviewer ledger for initial independent decisions and blinding notes.
Calculate results only from final adjudication records, with explicit `measured`,
`unavailable` and `not_applicable` values.

Prepare reviewer exports with opaque identifiers and a separate join map. Preserve raw
reports and append corrections to history. Treat local directory layout and Unix modes
as logical separation only; an actual access-control arrangement requires separate owner
approval and configuration before any real run.

## Consequences

- Repeated evaluation of the same inputs produces the same per-run result and digests.
- Human reviewers remain responsible for confirmation, novelty, known matches and
  duplicate grouping. Similarity is never used to decide defect truth.
- The evaluator does not run agents or produce aggregate/cross-arm comparisons.
- Hashes detect changed represented records but do not prove factual correctness,
  external artifact authenticity, reviewer independence or perfect blinding.
