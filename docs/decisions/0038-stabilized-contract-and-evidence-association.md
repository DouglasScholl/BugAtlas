# ADR 0038 — Stabilized contract presentation and evidence association

Accepted for Phase 09.7.8, pending PR integration.

## Context

A real-agent run completed with 10 involuntary BugAtlas rejections, duplicated and
placeholder observations, and outcomes citing evidence from another surface. The agent
reported that `explore_next` input appeared as an unknown type. The published schemas
represented every workflow request as `{"request": {"$ref": ...}}` and every routine text
field (`subject`, `target`, `evidence` items) as a bare `$ref` to a scalar alias, with a
case-folded `not.pattern` sanitizer repeated in each alias. Diagnostics could not follow
that indirection and reported "the declared type". Observation identity included the
target, so a target added later created a second observation. Outcome evidence was an
opaque string with no association check, while completed discoveries required the caller
to copy handles the server already held.

## Decision

- Publish self-contained input schemas: inline all `$ref`, drop schema-node titles,
  OpenAPI discriminator hints, repeated scalar-alias descriptions and the `not.pattern`
  sanitizer. State the text rule once in the tool description. Pydantic models still
  validate every request, so accepted inputs do not change.
- Diagnostics list the accepted fields for an unknown field and suggest the rename when
  exactly one required field is missing in the same object.
- Observation evidence in the workflow uses the evidence-handle pattern. An untargeted
  observation is attributed to the single authorized target that permits it. A targeted
  resubmission of an observation saved without a target enriches it in place; the ID
  derived from the untargeted fingerprint is accepted on import.
- Discovery evidence is optional and derived from the cited executed observations. One
  `discovery_grounding` check serves `completed_discovery` and `explore_next.discovery`.
- Outcome and result evidence handles attached only to other targets' observations are
  rejected as `evidence_surface_mismatch`. Unattached handles remain opaque and accepted.

## Consequences

- Clients that ignore `$ref` see concrete types. Client-side JSON Schema validation no
  longer pre-rejects sanitizer violations; the server rejects them before any write.
- Workflow observation evidence with spaces or other characters outside the handle
  pattern is now rejected; such values could never be cited by a discovery anyway.
  Stored observations are unchanged.
- The `explore_next` discovery path now requires at least one executed observation,
  as `completed_discovery` already did.
- BugAtlas verifies which saved observations a handle is attached to, never what an
  artifact shows. Factual support remains the agent's responsibility.
- No tool, Skill, persistence table or subsystem was added.
