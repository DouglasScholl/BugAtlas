# ADR 0039 — Routine MCP profile and flat v2 contracts

- Date — 2026-12-11.
- Status — `ACCEPTED` for R3 (B+C direction approved by the maintainer), pending PR review.

## Context

The R2 design measured 26 MCP tools (90,138 B of input schema and descriptions, 181,257 B
of output schemas) in the default profile. A real agent had to administer sessions,
targets, revisions, request IDs, evidence handles and investigation registration before
it could investigate an application. Historical rejections (R01–R10) came from that
administration, not from the application under test.

## Problem

Offer an agent-facing interface with fewer, flatter tools without weakening fail-closed
authorization, revision safety, idempotency, evidence association or persistence, and
without breaking installed Skills that still use the v1 tools.

## Alternatives considered

- Shrink the v1 tools in place. This breaks every installed Skill and still exposes
  administration.
- Omit output schemas. This is smaller, but untested hosts may need them. The MCP Python
  SDK validates `structuredContent` against them.
- A separate server binary. This duplicates configuration and installers.

## Decision and rationale

- **Three profiles.**
  - `legacy` is the default, with the 26 v1 tools unchanged.
  - `routine` has five tools: `get_catalog_info`, `start_exploration`, `explore_next`,
    `record_outcomes` and `finish_exploration`.
  - `full` has the routine five plus 21 advanced session and catalog tools.
  - Select a profile with `--tool-profile`, `BUGATLAS_TOOL_PROFILE` or
    `ServerConfig.tool_profile`. `get_catalog_info` reports `tool_profile` and `contract`
    (`routine-2`).
- **Flat, self-contained schemas.** Schemas contain no `$ref` and no null branches. Output
  schemas are compact (inlined, no descriptions or defaults) rather than omitted. Every
  material constraint stays in the input schema: enums, limits, patterns and required
  fields.
- **Structured restrictions (D1).**
  - `scope.restrictions` is required and may be empty.
  - Each item quotes the operator's words and states what it excludes.
  - A supplemental EN/PT detector can only reject a scope: undeclared, conflicting,
    unverifiable, or not in the statement. It never authorizes anything.
  - Exact component–operation pairs are stored in `Target.allowed_pairs` whenever they
    differ from the Cartesian product, and always when `discover_components` is set, so
    that discovered components gain no operation. All scope checks, discovery targets and
    analysis use these pairs.
- **Optional revision and request IDs (D2).**
  - The server derives idempotency keys from the tool, the session and the canonical
    payload.
  - A start retry with the same payload replays the same active session, because its
    identifier is derived from the key.
  - A start whose matching session is already terminal creates a new, independent session.
  - Optional `revision` keeps optimistic concurrency for clients that want it.
- **Advisory effort (D5).** `effort.investigations` and `effort.minutes` are estimates:
  exceeding them is reported as `over_budget`, not rejected. The hard limits of 100
  investigations and 500 revisions per session still apply.
- **Evidence labels (D6).**
  - Agents send short labels such as `lista-filtro.png`. Paths, `..` and credentials are
    rejected.
  - The server computes session-scoped handles.
  - The status is reported as `associated`, `unverified` or `missing`. The server never
    claims to have inspected content.
- **Text limits (D12).**
  - Scope statements, objectives and charters can have up to 2,000 characters.
  - Context stays at 300/500 characters (see deviations).

## Consequences and impact

- The routine schemas are 8,821 B of input schema and descriptions, plus 5,569 B of
  output schemas. The five routine-named v1 tools were 41,299 B and 62,466 B. These are
  byte measurements, not tokens and not usability.
- Legacy behavior is unchanged except for two things:
  - charters accept up to 2,000 characters;
  - `get_catalog_info` gains two fields.
- A session that uses exact pairs, or a statement over 500 characters, cannot be read by
  binaries older than R3. They refuse it with `invalid_session_data` (fail-closed). The
  store schema version stays 3 and is never falsified.
- Activating `routine` as the default is deferred to R5 (Skills) and R6 (integrated
  validation).

## Deviations from R2

- `start_exploration` and outcome items accept no observations; discoveries cite saved
  `observation_ids`. This fits the schema budget and keeps one observation path.
- No `investigation`, `minutes` or `actions` fields on outcomes.
- Context stays at ≤300/500 characters. Widening it broke R01 stabilization invariants.
- Subagents A–C were not used, because their files overlapped heavily. Only the
  independent reviewer (D) ran.

## References

- [Routine contract and migration](../ROUTINE_MCP_CONTRACT.md)
- [ADR 0040](0040-candidate-offer-lifecycle.md)
- [ADR 0026](0026-compact-mcp-initialization-schemas.md)
- [ADR 0038](0038-stabilized-contract-and-evidence-association.md)
- `evaluation/phase-r3/`
- TASK-051
