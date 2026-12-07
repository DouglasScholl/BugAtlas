# ADR 0022 — Benchmark integration and operator workflow

- Status: ACCEPTED
- Date: 2026-12-07
- Deciders: BugAtlas maintainers
- Related: TASK-024, [benchmark validation](../../benchmark/VALIDATION.md), [operator runbook](../../benchmark/OPERATOR_RUNBOOK.md), [ADR 0021](0021-deterministic-benchmark-analytics.md)

## Context

The P2/P3 contracts and services were not yet exercised together through the CLI. The
protocol required a reproducible recorded execution order, but no schedule operation
existed. Operators also needed one evaluation invocation per run and then had to edit
the bundle result array manually. Methodology pinning named agent client/version, but
the arm configuration did not capture it. Collection staging and finalized-file writes
needed failure-safe behavior.

## Decision

- Keep all benchmark preparation, evaluation and reporting in the standalone
  `benchmark` namespace. Continue to call the existing evaluator for per-run results;
  do not duplicate metric calculations or automate adjudication.
- Add an explicit `contracts.v1.3` arm-configuration revision containing required
  agent client and version fields. Preserve v1.0–v1.2 schemas unchanged. This is an
  additive reproducibility-contract correction; the experimental arms, conditions,
  metrics and comparison rules are unchanged. Formal source records must use the
  current arm configuration before execution.
- Pin the schedule procedure as `sha256-arm-ranking-v1` and retain its seed and full
  per-block order in a versioned schedule record. This implements the existing
  pseudorandom-order requirement without changing block size or run count.
- Add `evaluate-bundle` to invoke the current evaluator over all source runs, validate
  the combined bundle and write it once. Do not rewrite source inputs or prior results.
- Stage collection before publishing its directory and write finalized files through
  same-directory temporary files with exclusive creation. Preserve existing artifacts
  when a target path already exists or a write fails.
- Retain the no-go readiness checklist, manual access responsibilities and operator
  evidence requirements. Directory layout is not access-control enforcement; reset
  completion and reviewer independence remain external facts that the CLI cannot prove.

## Consequences

- Older arm records remain readable under their original schema revisions. New formal
  benchmark bundles must use arm-configuration contract v1.3 and record client/version.
- The end-to-end fictional test validates schedule generation, collection, integrity,
  blind export, synthetic decision mapping, adjudication validation, batch evaluation,
  analytics and all four outputs through the real CLI entry point.
- Five blocks remain descriptive. No agent trial, official run, external ground truth,
  runtime change, Agent Skill change or MCP tool is introduced.
- Formal execution remains no-go until the prerequisites in the operator runbook are
  completed. IMP-028 remains separate, and the final skill revision stays unfrozen
  until it and readiness validation are complete.
