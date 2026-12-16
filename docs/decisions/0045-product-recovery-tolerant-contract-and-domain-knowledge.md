# ADR 0045 — Tolerant routine inputs, preserved vetoes and domain knowledge

- Date — 2026-12-15.
- Status — `ACCEPTED` (merged by PR #79 at `51d1ac1`, reviewed head `9380c8e`).

## Context

In the S4 pilot an agent hit 3 rejections in 13 calls and stopped using BugAtlas.
Root causes, reproduced on fictional fixtures (see
[evaluation](../../evaluation/product-recovery/README.md)):

1. `start_exploration` (routine-3) rejected any component, operation or veto that was
   not in the catalog vocabulary, and `invalid_scope` was classed as `authorization`
   with `requires_operator: true`. A vocabulary miss read as a permission refusal.
2. Relation kinds were a closed enum (`equivalent_paths` rejected), relations could
   only cite keys of the current batch, and one bad relation aborted the whole batch.
3. A `blocked` outcome was reported as `not_evaluated` with evidence `missing`;
   `finish_exploration` showed `content_inspected: 0`, a constant.
4. Hypotheses restated the observed facts ("data consistency across views",
   "equivalent operation consistency"), a value difference on two endpoints of one
   component (100.00 vs 90.00) was never named, follow-ups after a pass offered
   "unexecuted variations" because routine records free text, never case IDs, and
   nothing about the application's domain informed the shortlist.

## Problem

Make ordinary agent wording succeed without widening any permission, keep every
legitimate refusal, and add domain-aware, non-invented exploratory suggestions,
deterministically and without new dependencies.

## Alternatives considered

- **Larger synonym tables only.** Fewer misses, but every new product word fails again.
- **Ignore unknown vetoes.** Rejected: silently drops a restriction.
- **LLM classification of terms or domains.** Rejected: non-deterministic, extra calls.
- **New tools for domains or context.** Rejected: the five-tool contract is coherent;
  one optional input and one optional response block suffice.

## Decision and rationale

- **Own terms.** A component, operation or condition with no catalog match is kept
  as written (slugged) and granted *exactly*; it never matches a catalog term by
  similarity. Normalizations and kept terms are reported in `StartResult.notes`.
- **Vetoes are never dropped.** An unknown veto is kept and enforced as given. A
  grant equal to, containing, or (for own terms) in the same operation family and
  object as a veto is rejected as `authorization_conflict`. Removing the grant is
  always safe; the diagnostic says so and never suggests removing the veto.
  Condition vetoes also deny planned conditions that contain all their words.
- **Error classes.** `invalid_scope`/`invalid_term` are argument errors
  (`mechanical`, retryable, no operator). `authorization_conflict` stays
  `authorization` but is agent-correctable. Unknown authorization codes still
  require an operator.
- **Relations.** `kind` accepts any words; known phrasings map to a kind, others
  become `related` with the wording kept in the description. `between` accepts keys
  from earlier batches (unique) and `OBS-` IDs. Unresolvable references are skipped
  and listed in `saved.skipped`; the batch is rejected only if nothing is usable.
  Legacy tools publish the original ten kinds unchanged (byte-pinned baseline).
- **Outcome coherence.** `blocked` is reported as `blocked`, its evidence is counted;
  `content_inspected` is replaced by `explored` counts and the report states that
  evidence counts are label associations.
- **Domain knowledge.** `knowledge/domains/*.yaml` (universal, ecommerce, helpdesk,
  network, cybersecurity, identity, financial; 45 rules) describe capabilities,
  invariants, business rules, dependencies and risks with an oracle and an explicit
  unknown. Domains are declared (optional `domains` on v3 start; unknown names are
  kept and reported, never rejected) or inferred from ≥2 distinct signals in the
  objective, targets and observations. A rule becomes a candidate only when its
  capability and rule signals appear in saved observations on one authorized surface,
  a `change` rule needs an observed change surface, and at most 3 per domain (1
  universal) and 6 per call are produced. Oracle provenance is `domain_knowledge`
  (`catalog_pattern` in the frozen legacy schema).
- **Context brief.** After a save that changes the active domains, `explore_next`
  returns `context`: domains, purpose, `seen` (capabilities with observations — facts),
  `unknown` (questions about requirements) and `discover` (conditional prompts).
- **Redundancy.** Value divergences on one surface are named when a `shared_data`,
  `equivalent_paths` or `cross_feature_persistence` relation links them, or when two
  readings name the same identifier and quantity word (reported as an inferred link,
  and only when no declared pair already covers it). Numbers compare numerically.
  Generic restatements are dropped when a divergence covers two of their records.
  Reported variations are mapped to offered case IDs (detail now shows each case's
  comparison) so a pass no longer re-offers executed cases.
- **Budgets.** Per-tool inputs 2,800 → 2,900 B, output schemas 6,000 → 6,400 B,
  v3 start 1,800 → 2,000 B and v3 inputs 8,000 → 8,200 B (8,052 B measured, with `domains`). Total inputs stay within 9,000 B (8,941 B, lower than
  before). The previous ceilings were met by forbidding the fields that let a call
  succeed; one rejected start costs more than the added schema bytes.

## Consequences and impact

- Compatible: every previously valid routine request behaves as before; previously
  rejected own terms now start. Legacy contract bytes are unchanged.
- Own terms are exact grants: an agent that misspells a catalog key gets a narrower,
  not a wider, permission, and sees it in `notes`.
- Domain rules describe common practice, not the product's requirements; candidates
  say so in their uncertainty and end with an open question.
- Review if pilots show own terms hiding real catalog matches, or domain candidates
  crowding out observation-grounded ones.

## References

- [TASK-068](../agents/TASKS.md#task-068--product-recovery-and-exploratory-intelligence)
- [Evaluation](../../evaluation/product-recovery/README.md)
- ADR 0039, 0041, 0044.
