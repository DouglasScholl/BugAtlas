# ADR 0008 — Bounded contextual hypothesis generation

- Status — ACCEPTED for implementation, pending integration review
- Date — 2026-12-01

## Context

The local knowledge catalog and retrieval API can identify relevant patterns and heuristics. Functional QA planning also needs to combine a supported operation, a feature relationship and a testing condition while preserving which facts remain uncertain. Catalog guidance and testing scope must have different effects on candidate admission.

## Decision

Use a separately validated YAML rule collection referencing the existing catalog and taxonomy. Each authored condition is one variant. Evaluate allowlists, exclusions, required facts and all-of blockers before using bounded retrieval signals and ranking. Use an explicit placeholder whitelist, preserve provenance, and keep the ranking separate from impact and cost. Limit rule, candidate, generated and result counts and serialized hypothesis bytes.

Content identifiers are stateless. Reproduce an explanation with the exact request and current catalog snapshot. MCP and CLI consume the same Python engine. Keep Playwright, evidence collection and authorization in the agent workflow. Baseline pattern retrieval and the knowledge-only catalog remain available.

## Consequences

QA contributors can author new mechanisms without code. The engine ranks a fixed, bounded frontier and reports missing context and truncation. Author judgments and schema validation cannot establish test effectiveness. Independent semantic review is needed for the new rule catalog. Preserve reproducible judgments and measured comparisons before changing the ranking or labels.

## Alternatives considered

- Open-ended Cartesian generation would increase repetitive candidates and obscure why a combination applies.
- A generic constraint solver or external model would expand the dependency and evaluation surface without a demonstrated need for the current operators.
- Persistent hypothesis lookup would require data lifecycle and identity decisions assigned to Phase 07.

[Engine and API](../HEURISTIC_ENGINE.md) · [Evaluation](../../evaluation/hypotheses/README.md)
