# ADR 0046 — Contextual evidence, applicability and fact-based memory for routine-3

- Date — 2026-12-16.
- Status — `ACCEPTED` (TASK-069 merged by PR #81 at `897cec4a23a7fe4aa8e0f593684a86716cc14061`, reviewed head `e7409042117d92a3fb569da039414b6cb2578e73`; independent technical review recorded as COMMENT, with no reproducible material blockers). Practical efficacy remains unvalidated; R6 acceptance is pending and R7 remains suspended.

## Context

After ADR 0045 the S4 pilot causes were fixed, but routine-3 still recommended generically.
Reproduced on fictional fixtures (see [evaluation](../../evaluation/exploratory-intelligence/README.md)):

1. The routine `Observation` had no entity or attribute, so entity-based divergence detection
   was unreachable from routine-3, and `condition` (an authorization construct) could not
   carry evidence context such as "while loading".
2. Domain rules were not gated by applicability: a counter rule appeared on empty
   collections and reference lists, a precedence rule on surfaces with no ordering, titles
   were rule boilerplate.
3. A later capture did not invalidate an earlier empty read; a passed investigation offered
   "remaining variations"; reproduction text told read-only sessions to change a condition.
4. Candidate IDs hash observation IDs, so history was lost when new captures arrived, and one
   fact appeared once per surface (planning runs per target).
5. Model-level validators of routine contracts fell back to "expected: object".

## Decision

- Add optional `entity`, `attribute`, `basis` to the routine observation. `basis` is excluded
  from the observation fingerprint when absent, so existing IDs are stable. The five routine
  tools and the legacy contract are unchanged. Schema growth: 7 233 → 7 352 bytes (+119; input schemas + descriptions 8 941 → 8 982, under the unchanged 9 000 limit after trimming redundant wording).
- `evidence_quality` labels each reading (transient/settled/unspecified, view, superseded,
  changed). `investigation_memory` defines a **fact key** (fact class, entities or surfaces,
  views) and detects later readings that differ. `HypothesisSource.fact_key` is optional.
- Domain rules gain `short`, `fact`, `entities`, `requires`, `unless`, `operations`,
  `blocked_when`; domains gain `includes`. Four domains were added (project_management,
  workflow_automation, saas, inventory); 60 rules in 11 domains.
- Planning: one candidate per relation or fact; satisfied facts and passed-with-evidence
  sources are closed; a suspicion is reproduced once; new evidence reopens; generic relationship
  candidates covered by an agreement or divergence are dropped; read-only scope covers
  procedures and variations.
- Diagnostics: the known cross-field routine errors name field, expected shape and an example.

## Consequences

- Positive: on the fictional dev/reserved scenarios, stale suspicions, repeated closed work,
  duplicate titles and non-read-only wording drop to zero; context is smaller despite +119
  schema bytes. These are simulated inputs; practical efficacy is **not** shown.
- Negative: lexical stability/empty detection (English and Portuguese words); entity-only
  dedup can merge unrelated attributes of one entity; naming convention of attributes matters.
- Compatibility and rollback: new sessions work with old data (every new field is optional,
  `basis` is left out of the observation fingerprint when absent, so existing IDs hold). The
  reverse does not: models forbid extra fields, so older code cannot read a session database
  that stored `basis` or a source `fact_key`. Do not roll back over a database written by this
  version. No budget limit was raised.

## Alternatives

- Putting context into `condition`: rejected, it is an authorization construct.
- Title-based dedup: rejected, titles are wording, not facts.
