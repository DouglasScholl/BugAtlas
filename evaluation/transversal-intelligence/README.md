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
