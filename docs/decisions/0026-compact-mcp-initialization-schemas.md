# ADR 0026: Compact typed MCP initialization schemas

- Status: Accepted
- Date: 2026-12-09
- Task: TASK-035 / IMP-035

## Context

Pilot 04 reported four rejected `start_exploration` calls without retained
arguments and a Codex tool representation with `request` shown as unknown. The
server's SDK-published schema encoded start/resume cross-field rules with
`allOf`, `if`, `then` and `not`. Reusable sanitized text definitions were also
serialized repeatedly across nested fields. The exact Codex representation and
historical payloads are unavailable, so their relationship to the rejections is
unconfirmed.

## Decision

Keep one typed `{request: ...}` object, mode-specific field descriptions and
examples. Keep start/resume cross-field checks in the authoritative Pydantic
runtime validator rather than in JSON Schema conditionals. Continue rejecting
unknown fields. Model sanitized `Text`, `Label` and `Term` as named reusable
schema definitions referenced at use sites. Authorization continues to require
explicit scope and restrictions; no permission is inferred from observations.

## Consequences

- Existing accepted start payloads remain valid, including omission of `mode`
  which defaults to `start`. Resume still requires its explicit mode and session
  ID, and rejects start-only fields at runtime.
- JSON Schema now accepts incomplete or contradictory mode combinations before
  they reach BugAtlas. Runtime rejects them before persistence with safe
  diagnostics and `state_changed: false`.
- Shared `$ref` definitions reduce repeated sanitized pattern/description
  serialization. Definition count and reference depth increase slightly.
- Authorization manifests/digests, structured exclusions, narrative
  restriction resolution, scoped component discovery, idempotency, sanitizer,
  and session recovery behavior are unchanged.
- SDK/STDIO compatibility is demonstrated by local tests; Codex compatibility
  and autonomous initialization reliability remain unverified until observed in
  the actual client.

## Alternatives considered

- Keep conditional composition: retains static cross-field validation but
  preserves the complex mode schema.
- Use a discriminated union: separates mode requirements but adds a union and
  discriminator schema, and risks rejecting previously valid omitted-mode
  requests during client-side validation.
- Add separate start and resume tools: simplifies each tool in isolation but
  expands the public tool inventory without evidence that it is needed.
- Keep one flat typed request with runtime cross-field validation: selected to
  preserve the existing tool, payload envelope and accepted requests while
  removing mode conditional constructs.

The before/after captures and measured schema sizes use the same SDK and compact
UTF-8 JSON serialization in the [MCP contract baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#imp-035--mcp-client-compatible-initialization-contract).
