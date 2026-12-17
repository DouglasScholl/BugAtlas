# ADR 0049 — Transversal failure mechanisms and economic context

- Date — 2026-12-16.
- Status — `PROPOSED` (task TASK-072; awaiting independent review of the final head).

## Context

A STDIO baseline on base `3307d5c` (nine fictional dev scenarios) showed: no scenario reached
a useful investigation in the first `explore_next`, mechanism-level failures (async completion
gap, stuck recovery, expired-after-renewal, orphan reference after migration) were reduced to
generic domain rules or the paging hypothesis, relations whose two ends sit on different
targets were invisible to per-target planning, and the operator's opening description was not
reused until an observation arrived.

## Decision

- **Mechanisms are catalog data, not code.** Eight capabilities and nine rules (UNIV-009 to
  UNIV-017) in `knowledge/domains/universal.yaml` (always active): async completion, recovery
  and dependency state, copy freshness, limits, expiry and renewal, migration references,
  configuration effect and partial batch outcome. Replication, idempotency, concurrency,
  lifecycle, referential integrity and paging reuse existing rules (UNIV-001..008, relation
  pattern `dangling_reference`). A rule may list `refs` (at most four existing pattern ids,
  validated); the applicability rationale cites them. No rule is per product.
- **`settled` trait.** A rule requiring `settled` is only ready when no cited reading is in
  flight (pending, processing, syncing, maintenance, waiting...). Otherwise it is conditional
  and states the missing condition: record the documented completion time and read again. The
  guard is released only by evidence: an explicit statement that the wait is over (deadline
  passed, timed out, `prazo vencido`; a denied one such as "not overdue" does not count) or a stated age longer than a documented limit. Durations keep their decimals (`1,5 horas`), units (`10min`, `2h`) and parts
  (`1 hour 30 minutes`). A bare
  duration ("after 2 minutes"), an unknown limit or an age within the limit keeps the check
  conditional; negated words ("no longer processing") do not count as in flight; a reading a
  later reading of the same entity already changed is history and does not sustain the check.
  A state-field hit alone is enough to ground a rule.
- **Cross-target relations.** `generate_session_hypotheses` also builds relation candidates
  across targets from the current readings. `_candidate_surface` anchors them on all cited
  surfaces and every surface must be authorized; they never widen permissions. They pass
  the same `_vet_candidate` as per-target candidates (request scope, target capability
  evidence, view comparability) and respect `exclude_candidate_ids`; only the caller's own
  component restriction applies there, because observations are already authorized per target. A stated
  requirement that allows a difference is cited as the oracle. Relation candidates rank above
  generic domain rules (`relational_grounding`), and generic paging is skipped when any
  grounded candidate exists.
- **Opening context.** `start_exploration` appends one line to the existing `notes`
  ("Understood from your description ...") from the `objective` and optional `domains`. No new
  field, no new call. `start_exploration` still has no required fields.
- **Recomputation, not an incremental cache.** Planning is recomputed from the snapshot on each
  call: 96 observations on 4 targets plan in about 0.84 s, 24 in 0.33 s (in-process). That is
  cheap next to a browser action, and a cache would need invalidation rules against
  supersession, vetoes and relations. Decision recorded; revisit if a session exceeds ~200
  observations.

## Consequences

- Output schemas are unchanged (they sit at their byte ceilings); the contract stays five
  tools with no mandatory extra call.
- Word lists for "in flight" and rule signals are English/Portuguese and lexical; a reading
  worded "generating" is not recognized (see the reserved result `res-report-generating`).
- Evidence is synthetic: see [evaluation](../../evaluation/transversal-intelligence/README.md).
