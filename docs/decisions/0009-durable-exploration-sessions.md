# ADR 0009 — Durable local exploration sessions

- Status — ACCEPTED for implementation, pending integration review
- Date — 2026-12-01

## Context

The engine produces contextual hypotheses from a rebuildable knowledge index. Exploration
state has a different lifecycle. It must survive process changes and concurrent writers,
retain context and authorization history, and support cross-agent handoff.

## Decision

Keep a dedicated local SQLite database with an application identifier, transactional
schema migrations and foreign keys. Store bounded typed records in relational tables.
Use one revision sequence per session, optimistic checks and a local exact-retry ledger.
Preserve the original scope and append context and activity revisions.

Derive coverage from explicit opportunities and actual outcomes. Keep budget sources
and denominators visible. Use the existing retrieval and heuristic engines as optional
inputs to scoped recommendations. The CLI owns portability files and administrative
deletion. MCP provides revisioned session operations over the same service. The host
agent owns browser actions and the trust assessment for collected evidence.

## Consequences

Independent clients can resume from persisted state. The local database is a durable
record and needs a backup practice. Scoped compact checkpoints preserve useful context
without loading the entire session. Reports and exports contain only validated supplied
data, with operating-system controls governing confidentiality. Human review remains
necessary for behavioral and evidence quality.

[Basis, lifecycle and operational details](../SESSIONS.md)
