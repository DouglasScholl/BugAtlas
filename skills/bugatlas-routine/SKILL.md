---
name: bugatlas-routine
description: Use the five BugAtlas planning tools with qa-exploration on an explicitly selected routine-2 or routine-3 server.
---

# BugAtlas routine adapter

You lead the exploration; BugAtlas adds optional knowledge. Area ranks, offers and follow-ups are suggestions, not tasks: run, adapt, defer or ignore them. Your own in-scope hypothesis may come first. Limits, vetoes, budget and evidence rules bind every test.

Check `get_catalog_info` once per connection before writing. State the loaded profile and contract; require the selected pair below. Stop on mismatch, missing fields or an unknown version; never retry under another contract.

## Open or resume

- With `area_survey`, `survey_areas` may rank known areas (when asked or useful; not again on unchanged facts). It grants and forbids nothing; the operator's focus stays.
- `routine-3`: omit `also_targets` unless copying one target's whole plan to other targets; never send `[]`. Interpret limits once; keep the original instruction. Omit work whose limits cannot be represented, or ask. A prohibition in the objective has no effect. Example with a deletion veto:

```json start_exploration
{"objective":"Check draft filtering","environment":"Lab","plan":[{"target":"Invoices","component":"data_table","operations":["filter"]}],"exclude":{"operations":["delete"]}}
```

- `routine` profile and `routine-2` contract require `scope.statement`, exact pairs and literal prohibition clauses. Follow the [v2 start and shared examples](references/routine-contract.md).
- On v3, own words are kept and listed in `notes`; a custom veto (`system_update`) does not veto `update`; name each action precisely. `objective` and `domains` are context.
- Call `start_exploration` once. Save session ID, plan, digest and revision. Resume with ID and digest on the same profile and store. Partial summaries grant nothing. A new area needs the operator and a new session; never widen one.

## Explore

1. `explore_next` saves observations (batch facts; link keys with `relations`) and offers candidates; `limit: 0` saves without offers. Ask when a fresh view may help, not before each test. `detail` gives steps or oracle. Offers register nothing; skip with `exclude` or silence.
2. Check limits, saved pairs and vetoes. Use an authorized interaction tool; stop on host or tool denial.
3. Batch actual results in `record_outcomes`: an offered `candidate`, or your own test as `discovery` citing saved IDs, variations and an evidence label. Record only attempts, never ideas or skipped offers.
4. Reconcile receipts, then `finish_exploration`; unexecuted offers are not gaps. Report evidence and gaps; acknowledge active work deliberately.

Own tests, offers and closing: [examples](references/own-tests.md).

Use one-line sanitized text without URLs, paths or secrets. Omit optional fields, never null. Retry lost responses identically. Stop on integrity or authorization conflicts; never weaken limits to clear an error.
