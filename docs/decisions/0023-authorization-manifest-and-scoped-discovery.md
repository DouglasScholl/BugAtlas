# ADR 0023 — Authorization manifest and scoped discovery

- Status: ACCEPTED
- Date: 2026-12-08
- Phase: 09.4.8.2 / IMP-031

## Context

The MCP audit found that prose restrictions could disagree with structured scope and
that old recovery records had no authorization provenance marker. Existing sessions
already keep a fixed structured `SessionScope` in the header; versioned context is stored
separately and checkpoints, handoff reports, and exports serialize the header.

## Decision

Add an optional v1.0 authorization manifest to session headers. For new sessions, its
SHA-256 digest covers the charter and structured scope, including denials and
target-specific component-discovery settings. The provenance label says only that the
content was recorded in a request. It is not a signature, an approval record, or proof
that a human consented. Existing headers with no manifest remain readable as legacy and
are never backfilled with invented provenance.

Normalize explicit allow and deny entries before checking their intersection. Reject
conflicts in new session creation and manifest-bearing imports before persistence. Keep
the shared scope model able to read historical overlaps: existing exclusions already
take precedence when evaluating a legacy scope. Preserve narrative restrictions and
require an explicit caller resolution for restriction-like text; do not parse
natural-language statements as executable policy. Scope errors identify the relevant
boundary and recovery action.

Add a default-off `discover_components` flag on each target. When enabled, it permits
recording observations of newly discovered components on that target while continuing to
enforce its explicitly listed operations and conditions. It never adds a target or
operation and does not authorize executing an operation observed in a feature.

Keep the manifest inside the existing header document and include it in checkpoints and
handoff/export records. This avoids table migrations and preserves IDs and revision
semantics. Validate the digest during load/import; linked resume can compare a previously
stored digest. Context updates cannot modify authorization.

## Consequences and limits

- Historical SQLite rows and exports stay readable; an absent manifest means unverified
  legacy provenance.
- Historical allow/deny overlaps remain readable with denial precedence. New records and
  manifest-bearing imports reject those overlaps before writing.
- An intact digest detects accidental content mismatch but is not tamper-proof against an
  actor who can edit both the scope and digest.
- A completely unrelated session cannot be compared with an unavailable original user
  message. Recovery must use an explicit link or the original record.
- BugAtlas cannot verify who supplied the request or enforce actions in an external
  browser.
- No MCP tool is added and browser execution remains outside the runtime.

## Validation

Fictional official-SDK STDIO and temporary-SQLite regressions cover canonical conflicts,
ambiguous prose, rejected-write state, discovery boundaries, context immutability,
manifest persistence, linked resume comparison, import/export, restart, legacy activation,
and historical allow/deny overlap compatibility. These checks do not measure autonomous
agent performance.
