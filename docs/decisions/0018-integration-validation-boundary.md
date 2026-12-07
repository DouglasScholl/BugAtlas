# ADR 0018: Validate adaptive exploration at the MCP boundary

- Status: Accepted for Phase 09.4.6.7 validation
- Date: 2026-12-07
- Related: ADRs [0014](0014-observation-relationship-engine.md),
  [0015](0015-invariant-hypothesis-planner.md),
  [0016](0016-compact-mcp-exploration-orchestration.md), and
  [0017](0017-adaptive-exploration-planning-and-coverage.md)

## Context

The observation, relationship, hypothesis, adaptive ranking, coverage and session services
were integrated over several phases. Their contracts need validation through a real STDIO
client and persisted records before the next exploratory pilot. Unit tests and offline
fixtures alone do not show that the public MCP workflow composes correctly.

## Decision

Keep the existing four high-level MCP operations and persisted session format. Validate
their composition with official SDK child-process STDIO clients, isolated SQLite stores,
fictional application observations and direct persisted-record checks. Keep scripted
structural evaluation separate from any claim about model behavior or defect discovery.
Only add regression coverage for demonstrated integration risks; do not add a public tool
or browser dependency for this phase.

## Consequences

The release-candidate check can verify schemas, transactions, revisions, idempotency,
recovery, adaptive lineage, coverage and reporting at the same boundary used by MCP clients.
Fictional outcomes cannot establish browser evidence quality or autonomous defect discovery.
Cross-platform package results and independent human review remain separate release gates.
