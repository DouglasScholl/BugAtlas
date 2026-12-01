# 0005 — Derived SQLite retrieval index

## Status

Accepted for Phase 03 implementation.

## Decision

Build a replaceable SQLite FTS5 cache from the validated canonical YAML snapshots.
Combine explicit taxonomy evidence and normalized lexical rank in a typed local
service. Keep full records, applicability prose and review flags in the canonical
catalog. Use explicit explanations and hard exclusions at the service boundary.

## Consequences

SQLite with FTS5 is a runtime capability requirement. The build and fingerprint
allow repeatable recovery from a lost or mismatched index. The API stays available
to future adapters without requiring network services or additional dependencies.
See [retrieval documentation](../RETRIEVAL.md) for lifecycle and score details.
