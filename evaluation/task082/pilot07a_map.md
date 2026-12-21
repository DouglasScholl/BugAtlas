# Pilot 07A ↔ synthetic replay: correspondence table

**Approximation.** The pilot's payloads were not kept and its transcript is
private. The replay (`pilot07a.py`) invents a fictional mail-gateway admin and
follows only the pilot's *transitions*: which tool, how many facts, which
`limit`, which kind of refusal, what was resent. Titles, quotes, entities,
conditions and evidence labels are stand-ins. Nothing here is a transcript,
and nothing in it is taught to the engine (no pilot names or IDs in `src/`).

Columns: **pilot** = what the pilot record shows; **replay** = how the
approximation reproduces it; **base** = `eb6c2d4`; **branch** = this branch;
**test** = where it is pinned (`tests/integration/test_pilot07a_replay.py`
unless noted).

| # | Tool | Pilot | Replay (approximation) | Base | Branch | Test |
|---|------|-------|------------------------|------|--------|------|
| 1 | get_catalog_info | ok | same | ok | ok | stdio = memory |
| 2 | survey_areas | ok; DNS and lists deferred as "basic"; anti-spam option echoed its fact as expected | 6 areas, budget 20 | "stated rule" from the area's own name; expected = fact | no rule from the area name; expected points to basis; deferral says what is missing | `test_survey_separates_fact_premise_and_question` |
| 3 | start_exploration | ok, 3 targets | `discover_conditions` on DNS and lists rows (needed for conditioned facts; approximation) | ok | ok | — |
| 4 | explore_next | ok, 5 facts, `limit 1`, 1 offer | same | RACE-002 offer, no origin | same offer + `basis: catalog RACE-002`, labelled area | `test_offer_names_origin_fact_and_readable_area` (test_retrieval_trace.py) |
| 5 | explore_next | refused: relation without `source`/`confidence` | `REL_BARE` | `invalid_arguments` | unchanged (must stay refused) | `test_historical_invalid_inputs_stay_refused` |
| 6 | explore_next | ok, resent with `source: observed`, `limit 0` | same | ok | ok | — |
| 7 | record_outcomes | refused: `variations` missing | same | refused | unchanged (must stay refused) | historical refusals |
| 8 | record_outcomes | refused; read as "create differs from create" | condition `boundary` on the citation, none on the result | message showed `form create` twice | message names the differing field: `condition differs (citation boundary, result none)`; retryable; `pending` refs | `test_condition_mismatch_names_the_differing_field` |
| 9 | record_outcomes | ok after reorder, condition dropped, batch split | same | ok | ok | — |
| 10 | record_outcomes | refused: one citation lacked a link; atomic batch refused both | entity `mx-b` vs `mx-a` | refused | still refused (no forged link); valid path in `historical_corrected` #10b: an observed relation | `test_corrected_resends_keep_evidence_and_leave_no_false_pending` |
| 11 | record_outcomes | ok, but fewer citations and shorter titles: edit and persistence evidence lost | same | ok; the refused items stay "unresolved" | same without `corrects` (legitimately pending); with `corrects` the evidence is kept and nothing stays pending | `test_uncorrected_resend_with_new_content_stays_pending`, `test_corrected_resends_keep_evidence_and_leave_no_false_pending` |
| 12 | explore_next | ok, `limit 0` | same | ok | ok | limits baseline |
| 13 | explore_next | ok, `limit 1`: "Address overlap" | list facts (batch add, dedup, mask, classify) | NET-001 "Address overlap: block-list", no origin | same rank (trace: domain NET-001 first on the newest surface; others cut by limit, none by bytes) + `basis: domain NET-001; from: "…"` | `test_trace_explains_the_address_overlap_offer` |
| 14 | explore_next | ok, `limit 0` (included a deletion restoring the lab) | same, deletion not marked | ok | ok; the deletion is **not** assumed to be cleanup | `test_delete_is_not_inferred_as_cleanup` |
| 15 | record_outcomes | refused: invalid outcome literal | same | refused | unchanged (must stay refused) | historical refusals |
| 16 | record_outcomes | ok | same | ok | ok | — |
| 17 | explore_next | ok, `limit 0` | same | ok | ok | limits baseline |
| 18 | record_outcomes | ok | same | ok | ok | — |
| 19 | finish_exploration | `completed_with_gaps`: 1 suspicion, 8 untouched areas, 3 unreconciled | same | 8 "untouched", 4 unreconciled (pilot 3: approximation) | 8 open areas, each with its reason; 4 unreconciled (no `corrects` sent in this trail) | `test_closing_names_why_each_area_is_open` |

Refusals that must stay refusals: #5, #7, #8, #10 and #15. The branch makes
them explainable and correctable; it does not accept them.

## The eight opportunities, reclassified

From the branch's closing on the historical trail (same content, no
`corrects`, no `cleanup` marker). "Base" is the pilot-era label.

| Surface (approximation) | Base | Branch reason | Category |
|---|---|---|---|
| Address lists / data_table update | untouched | 1 observation, no recorded test | observed without result |
| Address lists / data_table delete | untouched | 1 observation, no recorded test (unmarked restore) | restoration not declared; with `cleanup: true` it is named apart, not a gap (`correct` trail) |
| Address lists / data_table read | untouched | 3 observations, no recorded test | observed without result |
| Address lists / data_table create [type_conflict] | untouched (partially evaluated) | tested (inconclusive); open until followed up | tested, open result |
| DNS records / form create [duplicate] | untouched (partially evaluated) | tested (suspected_defect); open until followed up | real suspicion, kept |
| DNS records / form read | untouched | 1 observation, only support for an investigation; no own result | support only |
| DNS records / form create [boundary] | untouched | 1 observation, no recorded test (its result was dropped at #11) | lost evidence; covered in the `correct` and `historical_corrected` trails |
| DNS records / form update [empty_data] | untouched | 1 observation, no recorded test | observed without result |

Unexecuted offers are optional and never a gap (`test_ignored_offer_alone_keeps_completed`).
The suspicion stays open: no closing is made green by erasing it.

## Limit baseline (`limits.py`)

Independent copies: each cell replays the trail from scratch to the step and
sends it with the limit replaced. Results: `results/limits-base.json`,
`results/limits-branch.json`. Base and branch offer the same number of
candidates in the same order at every cell; `limit 5` returns 3–4 offers on
both because of the unchanged 2500 B shortlist ceiling. Omitted limit = 3 (the
public default is kept); `limit 0` returns no offer. Only the historical limit
of each step (marked `historical: true`) reconstructs the pilot; every other
cell is a simulation.
