# Own tests, offers and closing

Fictional examples on `routine-3`. Replace every ID with one this session returned. Your judgment chooses the next test; offers are optional input.

## Asking for a suggestion

Asking is cheap when it rides on a save you make anyway: `limit: 1` returns at most one suggestion, `limit: 0` none. Ask after a feature's facts are saved even if you already know your next test; a suggestion matters most when it names what you had not considered. Its `detail` `cites` the saved facts it starts from. A query that returns nothing is an answer too: the session's facts did not support a suggestion.

## A hybrid session

1. You suspect a rename does not reach the list: your own hypothesis.
2. Save the form facts, including the rule the form states, with `limit: 1`: `{"text":"Form allows 2 to 20 participants","source":"requirement","attribute":"participants",...}`.
3. The suggestion checks the stated 2–20 boundary; it cites the requirement.
4. You keep your rename test first. Save its steps with `limit: 0`.
5. The list shows a related record with a different total: a new relation.
6. Save it with `limit: 1`: the suggestion compares the two surfaces.
7. You adapt it: same comparison, but on the record you created. Record it as your `discovery`; record the boundary offer only if you ran it.
8. Close. Unexecuted suggestions stay optional.

This shows possibilities, not a required order.

## Choosing

- **Use a useful offer**: run it, then record it with its `candidate` ID.
- **Prefer your own hypothesis**: skip the offers and test yours; nothing needs to be recorded for a skipped offer.
- **Defer an offer**: leave it; pass its ID in `exclude` later only to see other offers.
- **Change priority**: when a result reveals a bigger risk, follow it; say why in one line when you report.
- **Investigate a surprise**: keep going on the same line without asking for new offers between steps.
- **Close with offers unexecuted**: they are counted as `offered_not_executed`, a suggestion count, not pending work.

Note the origin of each test for the operator: yours, suggested, complemented (an offer added a variation to your idea), adapted (you reshaped an offer) or unknown. Recording a `candidate` or a `discovery` is bookkeeping, not proof of influence. Record an offer's `candidate` only when you ran its check; a similar offer does not make your own test suggested.

## Own test, end to end

Save the executed steps without asking for offers. Give each step the same `entity` (or link them with an observed relation) and an evidence label. `saved.ids` returns the IDs by key; an unkeyed executed step is listed by its position.

```json explore_next
{"session_id":"SES-00000000000000000000000000000000","limit":0,"observations":[{"text":"Renamed tag Alpha to Beta and saved","target":"Projects","component":"form","operation":"update","entity":"tag-1","evidence":["tag-edit.png"],"key":"rename"},{"text":"List reloaded still shows Alpha","target":"Projects","component":"data_table","operation":"read","entity":"tag-1","evidence":["tag-list.png"],"key":"list"}]}
```

Record the result as a `discovery`: cite the primary executed step first, give the variations you ran (without them it is saved as not reported) and an evidence label. No candidate ID is needed or allowed; `target` may be omitted when the first citation names it.

```json record_outcomes
{"session_id":"SES-00000000000000000000000000000000","outcomes":[{"discovery":{"component":"form","operation":"update","title":"Renamed tag keeps old name in list","expected":"The list shows the saved name","expected_source":"Same record in editor and list","observation_ids":["OBS-000000000000000000000000","OBS-000000000000000000000001"]},"outcome":"suspected_defect","summary":"Editor shows Beta; list shows Alpha after reload","variations":["rename then reload list"],"confidence":"medium","evidence":[{"ref":"tag-list.png","shows":"Old name after reload"}]}]}
```

Cite the step that performed the result's operation first (an update for an update result), then reads of the same `entity` or steps linked by an observed relation, then a rule the same form states. A deletion checked elsewhere: save each later look as `"absent":true` with the deleted record's `entity`, `target`, `component` and an `operation` such as `read`; that is an observed interaction. A failed load, a missing permission or a search you did not run is not an absence: save it as a plain note.

A saved suspicion is settled by a later result that names it: run the check again and record it with `"follows":"INV-…"` (its `investigation` ID, same target). `confirmed_defect` or `passed` closes it; the earlier result stays. Without `follows`, an identical own test is refused as `duplicate_investigation`, with the saved ID in `valid_references`.

A passing own test uses the same shape with `"outcome":"passed"`. A discovery cannot be `blocked`: if your own attempt was prevented, save that as an observation and name it in the closing summary. Never record an idea you did not run.

One missing field refuses the whole batch and saves nothing: a `finding` needs `confidence` beside it; a `severity` needs `severity_rationale`; a `confirmed_defect` needs `evidence`, `finding` and `finding.reproducibility`. `incomplete_outcomes` lists every `missing` field with the indexes of the items that lack it, and one `PND-…` per result: resend the whole batch once with those fields. Record as you go and keep one call to fix a refusal, not only the last one of the budget.

## Closing

```json finish_exploration
{"session_id":"SES-00000000000000000000000000000000","summary":"Tag rename explored in depth; remaining offers judged low value"}
```

`completed` means no real gap remains. `completed_with_gaps` lists active, blocked or unverified work, unreconciled rejections (by title and error) and open areas, each with its reason: tested with an open result, only a supporting citation, observed without a recorded test, or not observed. A step saved with `cleanup: true` only restored your own change: it is named apart, not a gap; a deletion is never assumed to be cleanup. Unexecuted offers alone never cause it. `explored` counts queries, empty queries and silent saves, so a session that never asked differs from one whose questions found nothing. State why you stopped: objective met, budget, low remaining value, a limit or the operator's decision.

## Resuming

Call `start_exploration` with only `session_id`. `resume` returns the last observations with their IDs, open suspicions, findings and pending rejections; `omitted` counts what did not fit. Cite those `OBS-` IDs instead of saving the facts again. The scope does not change.

## Rejections

A rejection changes nothing. Read `field`, `detail` and `valid_references`, correct only that part and resend. `observation_not_found`: cite IDs from `saved.ids`. `invalid_discovery_evidence`: the detail names the citation and what differs (operation, target, entity or condition); `valid_references` lists saved steps that fit. Keep the citations of steps you ran: never relabel a step or invent a relation to pass. A refused batch of observations names every item outside scope; resend the rest once. `out_of_scope`: the surface is not authorized; do not reword it into an allowed one. A refused result gets a pending ref (`PND-…`, in `pending`). Resend the corrected result with `"corrects":"PND-…"` on the same target; operation, title and text may change. Without it only an identical resend clears the rejection; an abandoned one stays listed at closing. A lost response: resend the same call unchanged.
