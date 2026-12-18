# Own tests, offers and closing

Fictional examples on `routine-3`. Replace every ID with one this session returned. Your judgment chooses the next test; offers are optional input.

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

Record the result as a `discovery`: cite the primary executed step first, give the variations you ran and an evidence label. No candidate ID is needed or allowed.

```json record_outcomes
{"session_id":"SES-00000000000000000000000000000000","outcomes":[{"discovery":{"component":"form","operation":"update","title":"Renamed tag keeps old name in list","expected":"The list shows the saved name","expected_source":"Same record in editor and list","observation_ids":["OBS-000000000000000000000000","OBS-000000000000000000000001"]},"outcome":"suspected_defect","summary":"Editor shows Beta; list shows Alpha after reload","variations":["rename then reload list"],"confidence":"medium","evidence":[{"ref":"tag-list.png","shows":"Old name after reload"}]}]}
```

A passing own test uses the same shape with `"outcome":"passed"`. A discovery cannot be `blocked`: if your own attempt was prevented, save that as an observation and name it in the closing summary. Never record an idea you did not run.

## Closing

```json finish_exploration
{"session_id":"SES-00000000000000000000000000000000","summary":"Tag rename explored in depth; remaining offers judged low value"}
```

`completed` means no real gap remains. `completed_with_gaps` lists active, blocked or unverified work, unreconciled rejections and untouched areas. Unexecuted offers alone never cause it. State why you stopped: objective met, budget, low remaining value, a limit or the operator's decision.

## Rejections

A rejection changes nothing. Read `field` and `fix`, correct only that part and resend. `observation_not_found`: cite IDs from `saved.ids`. `invalid_discovery_evidence`: cite the executed step first, link steps by `entity` or an observed relation, and add an evidence label. `out_of_scope`: the surface is not authorized; do not reword it into an allowed one.
