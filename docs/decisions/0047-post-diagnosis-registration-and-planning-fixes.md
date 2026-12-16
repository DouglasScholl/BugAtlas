# ADR 0047 — Post-diagnosis fixes: follow-up findings, vetoed text, outcome labels, relation keys

- Date — 2026-12-16.
- Status — `PROPOSED` (task TASK-070; awaiting independent review of the final head).

## Context

A routine-3 session ended `completed_with_gaps`. The diagnosis (reproduced on fictional
fixtures, see [evaluation](../../evaluation/post-diagnosis/README.md)) found four causes:

1. `apply_outcomes_in` only deduplicated findings within one investigation, so the follow-up
   the planner returns after a suspicion produced a second finding for the same fact.
2. The planner filtered procedures only by read-only wording, so a vetoed or unauthorized
   operation (`import`, `export`) stayed in steps and variations.
3. `record_outcomes` grounded a discovery with an empty label list, so labels cited on the
   outcome never counted and the batch failed on the observations' own labels.
4. `_relation_fact_key` returned `None` without `entity_id`.

## Decision

- A follow-up outcome (`spec.parent_candidate_id`) whose finding has the same classification
  and cleaned title as its parent's finding adds no finding. A `limitations` note
  ("Seen again in INV-…") is appended to the existing one in the same transaction. The
  follow-up investigation and its evidence are kept. At closing, a follow-up suspicion
  without its own finding, whose parent is also suspected, counts as the same gap.
- `authorized_text` removes operations vetoed in the session, or gated operations outside the
  target's operations, from procedure steps and variations: a conditional step keeps its
  alternative, an enumeration loses the item, otherwise the step is dropped. It uses the
  existing restriction lexicon and runs before the read-only filter.
- `discovery_grounding` accepts the outcome's labels (`declared`) when the cited executed
  observations carry none. Observations are never rewritten; surface checks and
  `evidence_surface_mismatch` are unchanged; the rejection now names the missing outcome label.
- Relations without any entity use the subject-and-surface key; disagreeing entities still
  yield no key. Fact-level collapses count in `duplicate_count`.
- The routine skill states the discovery label rule (2,943 of 3,000 B).

## Consequences

- No schema, tool or migration change; five tools and byte ceilings are unchanged. Existing
  databases read as before; findings stored by this version hold an extra `limitations` note.
- Rolling back leaves such notes readable (the field already exists).
- Veto matching is lexical (English and Portuguese words) and can remove more than intended
  when a veto word is generic. Practical efficacy still needs a pilot.

## Alternatives

- Writing the outcome's labels onto the cited observations: rejected, it rewrites history.
- Merging the second finding into the first by moving evidence: rejected, finding evidence must
  belong to its own investigation.
