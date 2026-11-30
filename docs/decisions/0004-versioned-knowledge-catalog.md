# ADR 0004 — Versioned knowledge catalog

- Date — 2026-11-30
- Status — `ACCEPTED`

## Context

Phase 02 needs a portable, reviewable representation of exploratory QA knowledge. Contributors should be able to change the vocabulary and add entries through YAML.

## Decision

Use PyYAML 6 with a restricted safe loader and Pydantic 2 with strict, versioned models, following ADR 0002. The locked runtime dependencies both use the MIT license and support the project's Python version range. The Apache-2.0 PyYAML type stubs are a development dependency for strict Mypy checks.

Maintain one vocabulary mapping per dimension in the taxonomy document and one YAML record per entry in the source catalog. Keep entry IDs stable and version the format separately from content. Discovery and parsing collect file-level errors, model validation checks record shapes, and catalog validation checks unique IDs and vocabulary and knowledge references. Return the snapshot only after the full pass succeeds. The CLI uses the same loader as Python consumers.

## Consequences

Knowledge can be reviewed by ID and Git diff and consumed without credentials or a service process. Supporting an additional schema version requires deliberate loader support or a migration. The wheel delivers library and CLI code. Consumers supply the versioned knowledge directory. Future retrieval can build its index from the validated snapshot. Semantic claims and source attribution require human review.

## References

[ADR 0002](0002-local-first-architecture.md) · [ADR 0003](0003-python-bootstrap.md) · [Catalog](../../knowledge/README.md)
