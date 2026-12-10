# ADR 0034 — Target-scoped capability applicability

- Status: ACCEPTED
- Date: 2026-12-10
- Task: TASK-045 / Phase 09.6.6

## Context

Catalog patterns describe possible failure mechanisms. Lexical or category relevance does not establish that an application supports the required functionality. The Phase 09.6.5 evaluation produced six recommendations across two contexts whose required capabilities were absent. Existing observations, relationships, session revisions, authorization manifests and scope checks already provide workflow foundations, but pattern applicability had no structured capability prerequisites.

## Decision

Add an open, backward-compatible `required_capabilities` list to pattern applicability. Record capability evidence on queries and feature observations with target scope, provenance, uncertainty and one of observed, documented, inferred, absent, unknown or out-of-scope statuses. Capability status remains separate from authorization to execute an operation.

Retrieval relevance remains unchanged and reports prerequisite status separately. The existing hypothesis planner applies the gate before selecting actionable candidates: confirmed incompatibility suppresses the candidate, while unknown or inferred evidence remains conditional and can yield bounded context discovery. Explicit catalog exclusions and authorization/scope checks retain precedence. Target-specific session evidence is evaluated independently so one target does not establish another target's capabilities. Session revisions ensure plans read current observations.

Reuse existing observation, relationship and planner context-discovery structures. Do not add a capability enumeration, applicability engine, public MCP tool, dependency or production patterns.

## Consequences

- Older patterns remain valid with an empty prerequisite list.
- Unknown capabilities remain discoverable without being promoted to supported features.
- Responses carry applicability status and provenance, increasing serialized size.
- Pattern authors still need semantic review of the capability vocabulary and prerequisites.
- Synthetic checks establish behavioral properties only; real-world discovery impact remains unmeasured.

## Rejected alternatives

- Treating relevance scores as capability evidence would preserve false actionable matches.
- Treating missing evidence as absence would suppress exploratory discovery when application mapping is incomplete.
- A separate context engine or fixed capability taxonomy would duplicate existing workflow state and limit unfamiliar applications.
