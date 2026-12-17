# Transversal intelligence evaluation (TASK-072)

Scripted MCP STDIO journeys, run against a base checkout (`3307d5c`) and against the final head
with the same harness and fixtures.

```bash
uv run --locked python evaluation/transversal-intelligence/harness.py --checkout . --set dev --out after-dev.json
uv run --locked python evaluation/transversal-intelligence/harness.py --checkout <base-worktree> --set reserved --out before-reserved.json
```

## What is and is not measured

- Every observation and relation is **simulated** by the scenario file. Nothing was observed in
  a real application and no corporate system, credential or network was touched. The numbers
  describe planner behaviour on fixtures. They do **not** show that agents find more real
  defects; that needs a pilot with real agents (not run in this mission).
- Bytes are context size, not tokens or cost. No token saving is claimed.
- Every journey is the minimum scripted one (start + one `explore_next`). It measures the cost
  to the first useful investigation; it does not model an agent that explores for many rounds.

## Definition of "useful investigation" (fixed before the reserved run)

A shortlist candidate is **useful** when all of these hold:

1. its title matches the scenario's `useful` pattern (the mechanism the fixture was built to
   contain), and it is not the generic paging hypothesis;
2. it is **ready** (executable now), or it is conditional and states a specific missing
   condition (`needs`), such as "record the documented completion time and read again";
3. a generic consistency answer does not count just because a recommendation exists.

Other metrics: `executable` = ready candidates; `redundant` = repeated candidates for the same
footprint; `inapplicable_ready` = ready candidates whose title matches a scenario's
`must_not_be_ready` pattern; `false_positive` = a negative scenario where a defect was asserted
or a forbidden candidate was ready; `false_labels` = declared/inferred domain labels outside the
scenario's `domains_expected`; `cross_domain_useful` = useful candidates from a mechanism that
the scenario marks as `cross`.

## Dev and reserved sets

- `scenarios-dev.json` (9): used to shape the rules and planner. Every result was seen.
- `scenarios-reserved.json` (8): written after the dev set. **Run once on the frozen model for
  base and head. No rule was tuned afterwards.** Both sets were authored by the same agent, so
  independence is limited: the reserved fixtures reuse the vocabulary style of the dev ones.

## Results (base `3307d5c` vs head; journey = start + one `explore_next`, 2 counted calls each)

| Metric | Dev base | Dev head | Reserved base | Reserved head |
| --- | --- | --- | --- | --- |
| Scenarios with a useful investigation | 0/7 | 7/7 | 0/6 | 6/6 |
| ...of them ready (not only conditional) | 0 | 5 | 0 | 6 |
| Negative / insufficient scenarios with no useful investigation | 2/2 | 2/2 | 2/2 | 2/2 |
| Mandatory calls = total calls (9 / 8 journeys) | 18 | 18 | 16 | 16 |
| Optional `detail` reads | 13 | 22 | 16 | 23 |
| Mandatory start fields | 0 | 0 | 0 | 0 |
| Calls to the first useful investigation | none | 2 | none | 2 |
| Mechanical refusals | 0 | 0 | 0 | 0 |
| False positives in negative scenarios | 0 | 0 | 0 | 0 |
| Bytes sent (all journeys) | 6,420 | 6,420 | 5,398 | 5,398 |
| Bytes received (all journeys) | 15,518 | 19,158 (+23%) | 14,442 | 16,985 (+18%) |

Raw per-scenario numbers are in `results-{base,head}-{dev,reserved}.json`. Received bytes grow
because more candidates are returned and the agent reads more of them; no token saving is claimed and none was
measured. The number of calls does not change: the gain is in what the first call returns.

### Limits and failures found (not tuned afterwards)

- **Reserved set run once before one correction, once after.** The first reserved run on the
  head was identical to the post-correction run. The correction was made because the existing
  regression `test_exploratory_intelligence_scenarios` exposed spurious cross-target relation
  candidates from shared vocabulary; cross-target candidates now need a link (an observed
  relation, or a `via` word on the referring side). It is covered by
  `tests/integration/test_transversal_intelligence.py`.
- Review cycle on PR #85 (Codex, six P2 on the same family): cross-target relations skipped
  comparability, exclusions, request scope, capability evidence and discovered components, and
  the elapsed-wait heuristic accepted a bare duration. They are fixed with regressions
  (`tests/integration/test_transversal_intelligence.py`, `test_transversal_audit.py`,
  `tests/unit/test_wait_elapsed.py`); the dev and reserved recommendations did not change.
- Residual risk: the in-flight word list and duration/limit parsing are lexical (English and
  Portuguese, minutes to days); other languages and phrasings ("generating", "uploading")
  are not recognized, so such a reading can produce a ready check.
- `res-report-generating`: the head offers the async-gap check as **ready** although the second
  reading says "generating". "generating" is not in the lexical in-flight list. This is a
  recorded miss, not a tuned fix.
- `res-negative-export-processing` has 1 executable candidate that is not the mechanism
  (not counted as useful, not a defect claim); `redundant` is 1 in two reserved scenarios.
- Extra inferred labels (`saas`, `financial`) appear in three fixtures; they never change
  authorization. Generic invoice/delivery candidates remain in some fixtures (pre-existing).
- Incremental update was not implemented: full recomputation took 0.17 s (8 observations),
  0.33 s (24), 0.47 s (48) and 0.84 s (96) in-process on this machine.
- Both sets were authored by the same agent; independence is limited. Nothing here shows that
  real agents find more real defects.
