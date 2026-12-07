# ADR 0017: Adaptive exploration planning and multidimensional coverage

- Status: ACCEPTED
- Date: 2026-12-07
- Task: TASK-018, Phase 09.4.6.5

## Context

The observation, invariant, variation, and compact MCP workflow could propose grounded
investigations, but prior outcomes and executed variation IDs did not alter the next
shortlist. Coverage described registered opportunities without separating observed
features, relationships, mechanisms, variations, and hypothesis evaluations.

## Decision

Keep `HypothesisPlanner` as the single candidate generator and apply a deterministic
outcome-aware ranking pass inside the existing `explore_next` operation. Persist bounded
variation IDs, kinds, dimensions, lineage, and relationship references in existing
investigation records. Classify variation results from the existing atomic outcome write.
Suppress completed and blocked repeats; produce focused reproduction after suspected
behavior and permit blocked follow-up only after a newer relevant observation. Incorporate
oracle basis, estimated effort, interaction budget, and source diversity as explainable
ordering signals.

Extend the existing coverage model with independent dimension records and explicitly
unknown target areas. Preserve existing fields; do not publish one universal coverage
percentage. Keep all four high-level MCP tool contracts and transaction boundaries.

## Consequences

- Session restart and exact outcome replay retain adaptive state without a competing
  database or public planner API.
- A pass applies only to reported variation IDs. Legacy free-text variation notes cannot
  be attributed to proposed cases.
- Budget fit uses agent-reported interactions and ordinal estimated effort. BugAtlas does
  not inspect browser calls or guarantee execution cost.
- Coverage denominators describe recorded scope and work; functionality outside observed
  and registered evidence remains unknown.
- Offline fixture results are structural and do not establish defect discovery gains.

## Alternatives considered

- Add a second planner service or MCP tool: rejected because the current planner and four
  high-level tools already provide the integration points.
- Treat one passing representative as dimension-wide validation: rejected because it
  overstates evidence.
- Combine coverage dimensions into a percentage: rejected because denominators differ.

## References

- [Planner and coverage contracts](../HYPOTHESIS_PLANNER.md)
- [Workflow contract](../SIMPLIFIED_MCP_WORKFLOW.md)
- [Evaluation](../../evaluation/adaptive/README.md)
