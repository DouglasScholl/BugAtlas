---
name: bugatlas-routine
description: Use the five BugAtlas planning tools with qa-exploration on an explicitly selected routine-2 or routine-3 server.
---

# BugAtlas routine adapter

You lead the exploration; BugAtlas adds knowledge you may lack. Area ranks, offers and follow-ups are suggestions, not tasks: run, adapt, defer or ignore them. Limits, vetoes, budget and evidence rules bind every test.

Check `get_catalog_info` once per connection before writing. State the loaded profile and contract; require the selected pair below. Stop on mismatch, missing fields or an unknown version; never retry under another contract.

## Open or resume

- With `area_survey`, `survey_areas` may rank known areas (once, or on new facts). It grants and forbids nothing.
- `routine-3`: omit `also_targets` unless copying one target's whole plan to others; never send `[]`. Omit work whose limits cannot be represented, or ask. A prohibition in the objective has no effect. Example with a deletion veto:

```json start_exploration
{"objective":"Check draft filtering","environment":"Lab","plan":[{"target":"Invoices","component":"data_table","operations":["filter"]}],"exclude":{"operations":["delete"]}}
```

- `routine` profile and `routine-2` contract require `scope.statement`, exact pairs and literal prohibitions: [v2 examples](references/routine-contract.md).
- On v3 a custom veto (`system_update`) does not veto `update`; read `notes`.
- Call `start_exploration` once; save ID, digest and revision. Partial summaries grant nothing. A new area needs the operator and a new session; never widen one.

## Explore

1. Form your next test first. Then save facts with `explore_next`: a rule the screen states (limit, required field) as `source: requirement` with `attribute`; a record looked for and not found as `absent` with entity, target, component and operation.
2. Having your own next test is no reason to skip a look. Once a feature's facts are saved, use that save with `limit: 1` for one complementary suggestion; repeat on a new requirement, relation, surprise or area, and before closing with budget left. `limit: 0` keeps a save silent while you deepen. Asking and running are separate choices.
3. Check limits, saved pairs and vetoes; use an authorized interaction tool.
4. `record_outcomes`: an offered `candidate`, or your own test as `discovery` with `variations`; first cite the step you executed, then its reads or rule. Record only attempts, never ideas or skipped offers. A step that only undoes your own change: `cleanup: true`.
5. Fix a refused result from its error; resend it with `corrects` (its pending ref). Then `finish_exploration`; unexecuted offers are not gaps.

Own tests, offers, rejections and closing: [examples](references/own-tests.md).

Use one-line sanitized text without URLs, paths or secrets. Omit optional fields, never null. Retry lost responses identically. Stop on integrity or authorization conflicts; never weaken limits to clear an error.
