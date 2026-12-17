# Architecture decisions

Use one file per decision and start from the [ADR template](TEMPLATE.md). Name records with a four-digit sequence and English slug. Coordinate numbers when working in parallel and verify the sequence after syncing `main`.

| Status | Meaning |
| --- | --- |
| `PROPOSED` | Under consideration. |
| `ACCEPTED` | Current decision. |
| `DEPRECATED` | Retired without a replacement. |
| `SUPERSEDED` | Replaced by another ADR. |

Keep historical ADRs. Link old and new records when replacing a decision and update the [current architecture](../ARCHITECTURE.md) after integration.

- [ADR 0001 — Git-backed contributor context](0001-git-backed-context.md)
- [ADR 0002 — Local-first architecture and integration boundaries](0002-local-first-architecture.md)
- [ADR 0003 — Python bootstrap and dependency adoption](0003-python-bootstrap.md)
- [ADR 0004 — Versioned knowledge catalog](0004-versioned-knowledge-catalog.md)
- [ADR 0005 — Derived SQLite retrieval index](0005-derived-retrieval-index.md)
- [ADR 0006 — Local MCP STDIO adapter](0006-local-mcp-stdio.md)
- [ADR 0007 — Portable Agent Skills and offline evaluation](0007-portable-agent-skills.md)
- [ADR 0008 — Bounded contextual hypothesis generation](0008-bounded-contextual-hypotheses.md)
- [ADR 0009 — Durable local exploration sessions](0009-durable-exploration-sessions.md)
- [ADR 0010 — Private source checkout as the current distribution](0010-private-checkout-distribution.md)
- [ADR 0011 — Portable package resources and user storage](0011-portable-package-and-user-storage.md)
- [ADR 0012 — Context-first exploratory intelligence](0012-context-first-exploratory-intelligence.md)
- [ADR 0013 — Safe skill migration and destination defaults](0013-safe-skill-migration-and-destination-defaults.md)
- [ADR 0014 — Session-scoped observation and relationship records](0014-observation-relationship-engine.md)
- [ADR 0015 — Observation-driven invariant and hypothesis planner](0015-invariant-hypothesis-planner.md)
- [ADR 0016 — Compact MCP exploration orchestration](0016-compact-mcp-exploration-orchestration.md)
- [ADR 0017 — Adaptive exploration planning and multidimensional coverage](0017-adaptive-exploration-planning-and-coverage.md)
- [ADR 0018 — Validate adaptive exploration at the MCP boundary](0018-integration-validation-boundary.md)
- [ADR 0019 — Separate benchmark preparation contracts from execution](0019-benchmark-preparation-contracts.md)
- [ADR 0020 — Keep benchmark evaluation local and review-driven](0020-benchmark-evaluator-boundary.md)
- [ADR 0021 — Deterministic benchmark analytics and report isolation](0021-deterministic-benchmark-analytics.md)
- [ADR 0022 — Benchmark integration and operator workflow](0022-benchmark-integration-and-operator-workflow.md)
- [ADR 0023 — Authorization manifest and scoped discovery](0023-authorization-manifest-and-scoped-discovery.md)
- [ADR 0024 — Exploration lifecycle and discovery guidance](0024-exploration-lifecycle-and-discovery.md)
- [ADR 0025 — Local provenance-aware telemetry](0025-local-provenance-aware-telemetry.md)
- [ADR 0026 — Compact typed MCP initialization schemas](0026-compact-mcp-initialization-schemas.md)
- [ADR 0027 — Explicit scoped functional condition discovery](0027-authorized-condition-discovery.md)
- [ADR 0028 — `explore_next` invocation and recovery contract](0028-explore-next-invocation-and-recovery.md)
- [ADR 0029 — Spontaneous investigation registration](0029-spontaneous-investigation-registration.md)
- [ADR 0030 — Actionable and safe MCP diagnostics](0030-actionable-safe-mcp-diagnostics.md)
- [ADR 0031 — Telemetry measurement boundaries and snapshots](0031-telemetry-measurement-boundaries.md)
- [ADR 0032 — Progressive MCP response profiles](0032-progressive-mcp-response-profiles.md)
- [ADR 0033 — Independent browser MCP accounting](0033-independent-browser-mcp-accounting.md)
- [ADR 0034 — Target-scoped capability applicability](0034-target-scoped-capability-applicability.md)
- [ADR 0035 — Direct catalog procedures and completed discoveries](0035-direct-catalog-and-completed-discoveries.md)
- [ADR 0036 — Self-contained installers and versioned activation](0036-frictionless-installation.md)
- [ADR 0037 — Shared target-reference resolution](0037-shared-target-reference-resolution.md)
- [ADR 0038 — Stabilized contract presentation and evidence association](0038-stabilized-contract-and-evidence-association.md)
- [ADR 0039 — Routine MCP profile and flat v2 contracts](0039-routine-mcp-profile-and-flat-contracts.md)
- [ADR 0040 — Candidate offers and atomic outcome registration](0040-candidate-offer-lifecycle.md)
- [ADR 0041 — Exploratory value model and a single recommendation path](0041-exploratory-value-model-and-single-recommendation-path.md)
- [ADR 0042 — Methodology Skill, routine adapter and profile-aware Skill migration](0042-methodology-skill-and-routine-adapter.md)
- [ADR 0044 — S1 · Smaller planning scope (proposed)](0044-simplification-s1.md)
- [ADR 0045 — Tolerant routine inputs, preserved vetoes and domain knowledge](0045-product-recovery-tolerant-contract-and-domain-knowledge.md)
- [ADR 0046 — Contextual evidence, applicability and fact-based memory for routine-3](0046-exploratory-intelligence-context-evidence-and-memory.md)
- [ADR 0047 — Post-diagnosis fixes: follow-up findings, vetoed text, outcome labels, relation keys](0047-post-diagnosis-registration-and-planning-fixes.md)
- [ADR 0048 — Evidence-based domain classification and relation planning](0048-evidence-based-domain-classification-and-relation-planning.md)
- [ADR 0049 — Transversal failure mechanisms and economic context](0049-transversal-mechanisms-and-economic-context.md)
- [ADR 0050 — Exploration recovery and matched evaluation](0050-exploration-recovery.md)
- [ADR 0051 — Area choice before the plan, coverage memory and equivalent checks](0051-area-choice-before-the-plan.md)
