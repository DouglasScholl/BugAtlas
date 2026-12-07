# ADR 0019 — Separate benchmark preparation contracts from execution

- Status: ACCEPTED
- Date: 2026-12-07
- Deciders: BugAtlas maintainers
- Related: TASK-021, TASK-022, [benchmark protocol](../../benchmark/README.md)

## Context

BugAtlas has local validators for authored evaluation fixtures and fictional MCP
workflows, but the proposed functional QA comparison needs distinct contracts for run
conditions, raw agent claims, evidence, evaluator-only truth, adjudication and
aggregates. Putting evaluator truth or real target material in the repository or runtime
would compromise isolation. Combining preparation with an agent runner or evaluator
would also make it harder to review the access boundary before any trial is authorized.

## Decision

Keep benchmark preparation under `benchmark/`, separate from existing `evaluation/`
fixtures and runtime modules. Use versioned JSON Schema for record shape and a small
Python helper for cross-record consistency. Reuse the existing `jsonschema` development
dependency. Keep actual ground truth and adjudication records external and
evaluator-only; check in only explicitly fictional contract fixtures.

Represent unavailable and not-applicable telemetry with tagged null-valued records;
numeric zero is reserved for an observed zero. All three arms use the same run-result
shape, with BugAtlas-only metadata marked not applicable for arms without BugAtlas MCP.
The first sample proposal is five matched executions per arm and remains descriptive,
not a power guarantee.

This phase adds no agent runner, application-specific evaluator, dashboard, analytics
engine, runtime API, MCP contract, catalog change or Agent Skills change.

## Consequences

- Reviewers can validate record structure and references without running agents or
  seeing real ground truth.
- Cross-record invariants such as evidence ownership, known-match uniqueness and
  adjudication consistency are testable in the repository.
- Phase 09.5-P2 implements local collection, reviewer preparation and deterministic
  per-run evaluation. Aggregate and cross-arm analysis remains separate work. A local
  directory layout is not an access-control system; real storage still needs an owner
  approved boundary.
- JSON Schema checks structure; it cannot establish that requirements, evidence or
  reviewer judgments are factually correct.
