# TASK-081C — H26 and H20 before merge

Last stabilization round of PR #95 before Pilot 07. Two holdout misses of
TASK-081B ([review](TASK_081B_REVIEW.md)) were diagnosed and fixed with general
rules; thresholds (score 75, two shared stems, top 3), the vocabulary, the
recent-readings strategy, budgets and tie-breaks are unchanged.

**H20 and H26 are known regressions from now on.** Their original holdout
result (TASK-081B) stays the reference; passing them now is not independent
evidence. The independent evidence is the new set in
`evaluation/task081c/contexts_independent.json`, written by a separate agent
without sight of the implementation and committed (`91db987`) before its only run.

## Diagnosis

| | H26 (PT, scheduled notices) | H20 (EN, reply templates) |
| --- | --- | --- |
| Offer before | STATE-015 first, ready, 406 B | RECOV-013 second, ready, 413 B |
| Retrieval | 86.3, shared `publi`, `sched` | 75.2, shared `reque`, `sav` |
| Where it was lost | `applies_when` / `does_not_apply_when` were only copied into the prerequisites; nothing compared them with the readings. "Não existe rascunho separado" denies STATE-015's "later distinct draft". | `reque` came from the template's *name* ("Refund request"); a name counted as an affirmed word. |
| Counted as incompatible? | Yes — STATE-015 is in H26's forbidden list. | No — RECOV-013 is not in H20's forbidden list (commerce patterns are); H20 was an abstention failure, not an incompatible offer. |
| Other mechanisms | The dynamic domain probe "Version restore" is still offered for H26 (see limitations). | A comma list after a denial ("no amounts, orders or payment fields") affirmed `payme`: fixed too. |

## Fixes

1. **Record names** (`reading_terms.unnamed`, `d59997a`). A span after a naming
   word (named, called, chamado, de nome…), a quoted span next to a record noun
   (template, registro…), or between an article and the noun it names ("the 'X'
   response") is a label and no longer yields affirmed stems or named
   capabilities. A quoted control ("the 'Refund' button") and quoted text the
   product shows ("the 'Invalid date' message") are kept. A short comma list
   that continues a denial stays denied.
2. **Preconditions and exceptions** (`applicability_readings`, `599b3c8`). Each
   part of `applies_when` is *confirmed* by an affirmative clause sharing a
   distinctive stem, *denied* by a clause saying the thing does not exist (not a
   denied action: "não permite alterar o horário"), or open; doubt never
   confirms. Contradictions follow the newest revision unless the other side
   has stronger provenance (observed over stated), else stay open. Same target
   only; the pattern's own components/operations and actor words do not count.
   - denied part, or an exception whose every distinctive stem one clause
     affirms → the pattern is dropped (trace reason `denied` / `excluded`);
   - a part left open beside a confirmed part → a retrieval offer is
     `conditional`, not ready; silence on every part leaves retrieval as it was.

## Regression tests

`tests/integration/test_routine_three_applicability_readings.py` (17 cases
through the routine-3 MCP tools) and new unit cases in
`tests/unit/test_reading_terms.py` (names, absence vs denied action, doubt,
contradiction table, list denials). On `63edc54` seven of the MCP cases fail
(H26 A, B, D, E, F-older-observation; H20 A; H20 F import); all pass now. H20 B,
D, E, G did not reproduce on `63edc54` and are kept as guards.

## Results (limit 3; files in `evaluation/task081c/results/`)

| Indicator | TASK-081B | TASK-081C |
| --- | --- | --- |
| C01–C19 first catalog offer | 8/19 | 8/19 |
| Holdout hit@1 / hit@3 | 5/10 / 8/10 | 5/10 / 8/10 |
| Holdout correct abstentions | 4/6 | 6/6 (H20, H26: known regressions) |
| Holdout incompatible | 1/26 | 0/26 |
| Dev (all metrics) | — | identical |
| Pair parity (dev, holdout, C pairs) | 7/7, 8/8, 3/3 | 7/7, 8/8, 3/3 |
| Max candidate / response / detail | 438 / 2290 / — B | 438 / 2290 / 2998 B |
| Patterns / heuristics | 130 / 26 | 130 / 26 |

Changes outside H20/H26: **H18** (EITHER_ACCEPTABLE, not in hit metrics) loses
TIME-001 from the first three: its "date filter promises a defined local day"
is open while "records store instants" is confirmed, so the offer is
conditional and ranks below TIME-007/TIME-011. The tester's own reading says
they still plan to check it, so the gap is real, but it is a loss. Dev, C01–C19
and C pairs at limits 0/1/3/5 are unchanged.

Real stdio (`stdio-h20-h26-l{0,1,3,5}.json`): no catalog offer for H20 or H26
at any limit; C01–C19 recaptured in `stdio-c01-c19.json`.

## Independent contexts (new, run once)

12 contexts (6 PT, 6 EN), pre-registered. Reported separately:

| Metric | Result |
| --- | --- |
| Incompatible offers | 0/12 |
| Correct abstentions | 3/5 (I01 TIME-002, I02 DATA-011 offered) |
| hit@1 / hit@3 (catalog-expected, 6) | 1/6 / 1/6 (I08 RULE-009) |
| Insufficient information (I09) | no offer |

Misses, not tuned: I01 reads "mesmo fuso" as time-zone evidence (an implicit
exclusion: one time zone); I02 matches DATA-011 on "saved, reopened"; I05,
I10, I11 have the right pattern retrieved but fewer than two shared stems;
I04 offers SEARCH-005 instead of UI-010. Recall on unseen wording remains the
main weakness of the retrieval path.

## Limitations

- Precondition parts are read lexically: synonyms the vocabulary lacks
  ("versions" for "draft") neither confirm nor deny.
- Readings recorded in one call share a revision; their order is unknown, so
  only provenance separates them.
- Dynamic domain probes (e.g. "Version restore") are not gated by absence
  readings; the fix covers catalog patterns.
- `capability_supported` (presumed capabilities) still reads every word,
  negated ones included.
- H17 and H24 stay as documented in TASK-081B.
