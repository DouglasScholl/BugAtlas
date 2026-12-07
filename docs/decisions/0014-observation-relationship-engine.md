# ADR 0014 — Session-scoped observation and relationship records

- Status — ACCEPTED for Phase 09.4.6.2 implementation
- Date — 2026-12-06

## Context

Pilot reports point to limited exploratory depth and input variation, but do not establish
comparative effectiveness. Agents need a low-overhead way to preserve observations,
uncertainty, evidence handles and explicitly supported functional relationships across a
session and process restart. Existing SQLite sessions already provide authorization,
revision checks, retry receipts, append-only activities and portability.

## Decision

Add an optional domain-independent observation and relationship extension to the existing
SQLite session store. Store bounded structured records in relational tables and keep the
same session transaction and revision sequence. Use open text for agent terminology and
small controlled enums only for record shape and provenance. Keep records separate from
the versioned application context and coverage opportunities.

Stable IDs and fingerprints are deterministic over session and structured content.
Deduplicate exact reports while merging evidence handles, and preserve different values
as distinct facts so contradictions remain visible. A relationship cites same-session
observations or explicitly carries inferred provenance and confidence. Deterministic
discovery is limited to explicit shared entity identifiers across targets and explicit
parent identifiers matching reported entities. Do not derive relationships from domain
membership or co-occurring terms.

Add a transactional SQLite migration, preserve legacy databases and exports, and validate
observation history during import. Expose a reusable service contract and compact summary;
leave the public MCP tool inventory unchanged until a future workflow can batch reports
with appropriate session authorization.

## Consequences

Agents can record partial facts and variation dimensions without classifying every detail
or supplying storage IDs. The records support later combinatorial exploration and
invariant-based hypothesis work, but this phase generates no hypotheses and runs no browser
actions. Evidence handles remain agent assertions. Deterministic links explain the exact
structured basis but do not prove application behavior. Structural regression results do
not measure defect discovery.

SQLite migration 3 adds an observation table, relationship table and reference join table.
Existing context revisions, coverage, investigation, finding and checkpoint contracts
remain separate. See the [schema and workflow guide](../OBSERVATIONS.md).
