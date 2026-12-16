# Exploratory intelligence evaluation (TASK-069)

Scripted STDIO journeys against the routine-3 server, run on a base checkout (`1099e5d`) and
on the final head with the same harness and fixtures.

```bash
.venv/bin/python evaluation/exploratory-intelligence/harness.py --checkout . --set dev --out after-dev.json
.venv/bin/python evaluation/exploratory-intelligence/harness.py --checkout <base-worktree> --set reserved --out before-reserved.json
```

## What is and is not measured

- Every observation, relation and outcome is **simulated** by the scenario file. Nothing was
  observed in a real application, no appliance, endpoint, credential or network was touched.
  The numbers measure planner behaviour on fixtures. They do **not** show that agents find
  more real defects; that needs a pilot with real agents.
- The scripted agent drops keys a server does not publish (an older server has no `entity`,
  `attribute` or `basis`), so "before" is the best an agent can do with the old contract.
- Counts below are checks passed / checks made. Response bytes are context size, not tokens or
  cost; no token saving is claimed.

## Dev and reserved sets

- `scenarios-dev.json` (8): used to shape rules and planner. Domains: network admin (three
  stability cases), project management, helpdesk, e-commerce, inventory, unknown domain.
- `scenarios-reserved.json` (5): identity, multi-tenant SaaS, financial period, network admin
  (empty collection, no ordering) and a single-reading case. Written after the dev set, run
  once before and once after.
- **The reserved run found a real defect** (the same generic relationship candidate listed
  twice with a copied-text title; a rule listed twice when two views were cited). It was then
  fixed in the planner, so the reserved set is no longer untouched for those checks. The first
  reserved result (4/6 duplicate-title checks failing) is kept in the PR description. Reserved
  fixtures were not edited to obtain approval. Both sets are authored by the same agent.
- Several reserved expectations are weak: `relation_hypothesis` passes on the base because the
  old planner also names the entity in the observation text.

## Which results were exposed during development

- Dev set: every scenario and result was seen while shaping rules and planner.
- Reserved set: its first run (4/6 duplicate-title failures) and the later reruns were seen,
  and the planner was changed after the first run (relation titles and one key per relation).
  After that, a review round changed the planner again (attribute-aware fact keys, unit-aware
  readings, `requires`/`operations` gates) and the reserved set was rerun, never edited. Treat the
  reserved numbers as exposed, not blind.
- Fixtures were never edited to improve a metric; one existing integration fixture
  (`test_observations.py`) was changed because two agreeing readings are now a satisfied fact.

## Results

| Metric (passed/total) | dev before | dev after | reserved before | reserved after |
| --- | --- | --- | --- | --- |
| stale suspicion dropped after a later stable read | 0/2 | 2/2 | n/a | n/a |
| closed investigation not repeated | 0/2 | 2/2 | n/a | n/a |
| satisfied fact not recommended again | 0/1 | 1/1 | 0/1 | 1/1 |
| not-applicable candidate not ready | 1/2 | 2/2 | 2/2 | 2/2 |
| relation hypothesis names the concrete relation | 2/5 | 5/5 | 2/2 | 2/2 |
| legitimate difference not asserted | 1/2 | 2/2 | 2/2 | 2/2 |
| benign difference not asserted as a defect | 0/2 | 2/2 | n/a | n/a |
| no duplicate titles per snapshot | 10/15 | 15/15 | 2/6 | 6/6 |
| read-only wording in procedures | 11/15 | 15/15 | 7/7 | 7/7 |
| calls / rejected | 26 / 0 | 26 / 0 | 11 / 0 | 11 / 0 |
| response bytes | 34 709 | ~30 900 | 12 545 | ~11 300 |
| routine tool-schema bytes | 7 233 | 7 352 (+119) | 7 233 | 7 352 |

The JSON files hold the per-scenario titles, readiness and checks (`before-*.json`,
`after-*.json`). Provenance counts per scenario are in each result's `provenance`.

## Adding a scenario

Add it to a new set file, state the purpose, mark it simulated, keep the expectations
independent of the product's own wording, run it on the base and the head, and keep
failures in the record.
