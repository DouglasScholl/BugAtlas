# ADR 0037 — Shared target-reference resolution

Accepted for Phase 09.7.7, pending PR integration.

## Context

The workflow derives a canonical target ID (`target_<hash>`) from each authorized label and
returns it in planning responses. Observation validation compared references only with the
slugged label, so the returned ID was rejected. The low-level context path accepted only
exact keys and saved out-of-scope surfaces silently. Agents therefore had no single
reference that worked everywhere.

## Decision

- One `TargetResolver` in `bugatlas.sessions.references` resolves target references for
  workflow observations, spontaneous discovery and low-level context updates.
- It accepts the exact canonical ID, the exact authorized label and their normalized form
  (case, accents, spacing and punctuation folded). The normalized form is accepted only
  when it is unambiguous.
- If different targets match, the reference is `authorization_ambiguous_target`; no
  preference is applied. An unmatched reference is `authorization_unknown_target`. Both
  return a bounded `valid_references` list drawn only from the authorized scope.
- No fuzzy matching, no implicit target creation, no new operation. New sessions whose
  normalized labels collide are rejected. The authorization digest, charter and exclusions
  of existing sessions are untouched.
- Components, operations and conditions share one `canonical_term`. Only explicit aliases
  apply; other languages and custom labels are never translated implicitly.
- Start and resume responses publish the target mapping so that later calls reuse it.

## Consequences

- Agents can persist observations with any reference BugAtlas returns.
- Context updates surface out-of-scope classification immediately in `scope_diagnostics`.
- Legacy sessions whose custom IDs collide with another target's label now receive an
  ambiguity error for that reference in the workflow path. The low-level context path keeps
  exact IDs first.
