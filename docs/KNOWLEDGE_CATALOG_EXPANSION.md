# Phase 09.6.5 — Knowledge Catalog Expansion and Validation

## Scope and evidence boundary

Inputs were the disclosure-approved `patterns.yaml`, `heuristics.yaml`, `enrichments.yaml` and `progress.json`. The progress record reports 1,230 analyzed titles across multiple runs; cross-run title uniqueness is unknown. Candidate counts were treated as hypotheses, not quotas. No source titles, identifiers, product names, mappings, workflows or proprietary content were copied into BugAtlas. The candidates do not establish confirmed defects or root causes.

The fetched `origin/main` and local base both resolved to `998f034ac79f9e2a6eda797194544dc2c10356d2` on 2026-12-10. The catalog and relevant runtime contracts had no later changes relative to the supplied comparison baseline.

## Candidate decisions

All 12 pattern proposals were retained as distinct, bounded hypotheses. Each requires documented functionality or policy, names conditions where it does not apply, uses ordinary supported interfaces and a contract-aware oracle, and remains `needs_human_review`.

| Candidate | Canonical ID | Distinct knowledge retained |
| --- | --- | --- |
| Invalid Request Produces Server Failure | `INPUT-011` | A documented invalid input ending in an internal failure, with permitted readback before any retry. |
| Audited Change Has No History Event | `DATA-013` | Missing required history event or actor after the policy's publication point; distinct from incorrect historical label attribution. |
| Operation Effects Escape Declared Scope | `RULE-011` | Mutation affects excluded targets or retention scope; distinct from search selection membership. |
| Recurring Work Completes Without a Next Occurrence | `STATE-013` | Active recurring schedule fails to expose/prepare its next occurrence after completion; distinct from calendar drift. |
| Parent Lifecycle Changes Leave Dependents Active | `DATA-014` | A documented parent removal, merge or cancellation fails to reconcile dependent relationships or reservations. |
| Supported Grouping Combination Fails to Produce a Report | `RULE-012` | A documented supported grouping combination fails or disagrees with an independent calculation; distinct from a stale derived total. |
| Ended Work Leaves Resources Behind | `RECOV-011` | A documented cleanup/rotation rule leaves an associated resource after bounded work ends. |
| Same-Named Dependents Collide Across Owners | `DATA-015` | Distinct dependents with the same permitted local name collide across owners or parents. |
| Stored Secret Is Revealed When Reopening an Editor | `ROLE-007` | A write-only protected field is visibly revealed in the ordinary editor, checked only with synthetic canary values and without retaining the value. |
| Configuration Resets Across a Supported Upgrade | `DATA-016` | A documented upgrade fails to preserve or migrate a nondefault configuration. |
| Read View Includes Records Outside Authorized Scope | `ROLE-008` | A supported ordinary read includes records excluded by the documented policy, using assigned synthetic identities and records only. |
| No-Change Apply Disrupts Unrelated Work | `RECOV-012` | A documented no-op apply disrupts an unrelated synthetic dependent operation. |

No individual proposal was rejected or consolidated from `patterns.yaml`. The progress record separately reports four `ALREADY_COVERED` hypotheses; those four descriptions are not present in the approved candidate files, so this report does not reconstruct or invent their identities. They resulted in no new entries. The approved heuristic file contains zero proposed heuristics; none were added.

## Existing entries enriched

All 15 enrichment hypotheses were applied to 13 stable IDs. Changes preserve the original mechanism and reasoning purpose; reviewed status remains `needs_human_review`.

| Entry | Version after change | Bounded enrichment |
| --- | --- | --- |
| `DATA-001` | 1.2.0 | Establish batch atomicity/per-item contract and read back each synthetic item before retry. |
| `HEUR-004` | 1.1.0 | Compare documented-equivalent input paths without assuming unpromised equivalence. |
| `HEUR-007` | 1.1.0 | Sample documented payload-size boundaries and establish effects before retry. |
| `HEUR-009` | 1.1.0 | Compare contract-defined localized, unit and list/detail representations. |
| `HEUR-011` | 1.1.0 | Separate failed sort completion from ordering; test declared comparator with distinguishable values. |
| `HEUR-013` | 1.1.0 | Check documented dependency readiness, including inactive states and valid fallback. |
| `HEUR-019` | 1.1.0 | Add independent oracles for related-list membership, computed results and documented API envelopes. |
| `HEUR-025` | 1.1.0 | Compare operation results for an assigned role after permission propagation, retaining object scope. |
| `HEUR-026` | 1.1.0 | Correlate terminal results with permitted readback while keeping correlation separate from proof of cause. |
| `RECOV-010` | 1.1.0 | Apply existing failure-feedback guidance to contract-invalid input and supported sorting; read state before retry. |
| `STATE-011` | 1.1.0 | Check dirty-form cancel behavior with a clean-form negative control. |
| `UI-002` | 1.1.0 | Check operability and keyboard focus for a modal popup; DOM placement alone is not a defect. |
| `UI-006` | 1.1.0 | Check reachability at supported narrow viewports; below-the-fold content remains valid if scrolling works. |

No new heuristic, taxonomy term, combination rule, applicability engine or public schema was added. Existing category and controlled vocabulary versions remain `1.0.0`. New protected-data and permission guidance is limited to assigned synthetic identities, synthetic values and ordinary documented interfaces; it adds no bypass, exploitation, secret extraction or raw payload procedure.

## Catalog and package results

| Measure | Baseline | After | Change |
| --- | ---: | ---: | ---: |
| Patterns | 102 | 114 | +12 |
| Heuristics | 26 | 26 | 0 |
| Combination rules | 32 | 32 | 0 |
| Knowledge records in retrieval index | 128 | 140 | +12 |

Canonical YAML validation, taxonomy validation, cross-reference integrity, unique identifiers, pattern/heuristic statistics, combination-rule validation, and canonical-to-package resource synchronization passed after integration. The packaged data mirrors all canonical knowledge files. Validation does not replace human semantic review.

## Fictional retrieval evaluation

Compared the baseline catalog at `998f034` with the integrated catalog using six independently written fictional contexts: a hierarchical permit registry with ordinary audit history, a greenhouse recurrence scheduler, a lab settings editor with a protected field, a public catalog with no scheduler, a public directory with no protected configuration, and a registry whose history capabilities were unknown. Three positive contexts used explicit feature/category context; two negative contexts declared absent features and excluded components; one incomplete context left history capability unknown. The target labels were the three exact new mechanisms.

| Measure | Baseline | After | Result |
| --- | ---: | ---: | --- |
| Exact target at rank 1 in positive cases | 0/3 | 3/3 | All three targeted patterns ranked first after the feature and category context was supplied. |
| Exact-target precision at K=5 | 0/15 | 3/15 (20%) | Author-labeled exact-mechanism metric; additional top-five records were not judged as broadly relevant. |
| Target in incomplete history context | Not in top 10 | Rank 1, `potentially_applicable` | Unknown capability remains visible as a hypothesis. |
| New-candidate recommendations in two negative top-10 results | 0 | 6 | Irrelevant/incompatible recommendations remain possible without the future applicability gate. |
| Sum of compact response JSON bytes for six cases | 20,161 B | 22,088 B | +1,927 B (+9.6%); bytes are not token savings. |

The negative outputs included audit, parent lifecycle, owner-scope and reporting hypotheses even where those capabilities were explicitly absent. Component exclusions removed the scheduler/secret cases where applicable, but cannot represent all prerequisites. This is a measured retrieval limitation and motivates Phase 09.6.6; no runtime applicability gate was implemented here.

The authored cases used these retrieval inputs and exact-mechanism judgments:

| Case | Context facets and query focus | Expected exact mechanism | After top results |
| --- | --- | --- | --- |
| Positive audit | `generic_web`; `workflow`, `data_table`; `update`, `read`; `historical_data`; `data_integrity`; ordinary permit history after parent change | `DATA-013` | `DATA-013`, `DATA-016`, `DATA-014`, `RULE-011`, `ROLE-008` |
| Positive recurrence | `generic_web`; `background_job`, `notification`; `submit`, `read`; `partial_completion`; `state_workflow`; next occurrence after recurring run | `STATE-013` | `STATE-013`, `RECOV-011`, `UI-004`, `RECOV-002`, `RECOV-001` |
| Positive protected field | `generic_web`; `settings_page`, `form`; `update`, `read`; `configuration_change`; `permissions_roles`; synthetic field masked after editor reopen | `ROLE-007` | `ROLE-007`, `RECOV-012`, `DATA-016`, `RULE-011`, `DATA-011` |
| Negative no scheduler | `generic_web`; `data_table`, `search_field`; `search`, `filter`; background jobs and notifications explicitly excluded | None | `SEARCH-001`, `SEARCH-002`, `RACE-001`, `SEARCH-004`, `ROLE-008`, `SEARCH-006`, `RULE-012`, `SEARCH-007`, `DATA-001`, `DATA-002` |
| Negative no protected settings | `generic_web`; `data_table`, `search_field`; `search`, `read`; settings, forms and authentication sessions excluded | None | `ROLE-008`, `RACE-001`, `DATA-013`, `SEARCH-002`, `SEARCH-004`, `UI-007`, `UI-008`, `RULE-012`, `DATA-014`, `SEARCH-007` |
| Incomplete history | `generic_web`; history behavior not known; text-only focus on history after a record change | `DATA-013`, provisional | `DATA-013`, `UI-004`, `SEARCH-002`, `SEARCH-008`, `RECOV-011`, `UI-008`, `INPUT-001`, `UI-003`, `STATE-004`, `STATE-013` |

The first three contexts declared their capabilities and used category facets to express the investigation focus. In the incomplete case no capability was asserted; the target was returned as `potentially_applicable`. In the two negative cases six returned new-entry matches across both top-10 lists had prerequisites absent from the fictional product context. This reflects the current retrieval contract and is a future applicability-gate requirement, not evidence of defective catalog data.

### Local retrieval cost sample

The same script built temporary SQLite indexes and ran 30 warm searches for each of the six contexts on Linux, CPython 3.12.14, SQLite 3.53.1. These single local samples are directional and are not a formal performance benchmark.

| Measure | Baseline | After | Change |
| --- | ---: | ---: | ---: |
| Index bytes | 413,696 | 446,464 | +32,768 (+7.9%) |
| One index build | 28.635 ms | 29.354 ms | +0.719 ms (+2.5%) |
| Warm search median (180 calls) | 5.983 ms | 6.772 ms | +0.789 ms (+13.2%) |
| Warm search p95 (180 calls) | 6.691 ms | 7.584 ms | +0.893 ms (+13.3%) |

Response byte counts are reported as serialized size only. They do not establish token counts or token savings. The retrieval fixtures are authored for this change and do not modify frozen benchmark fixtures or ground truth. They do not measure agents, real-world defects or defect discovery.

## Validation

The final command outcomes are recorded in [TASK-044](agents/TASKS.md#task-044--phase-0965-catalog-integration-and-validation) and its checkpoint. Coverage includes the Pydantic-backed catalog loader/validator, taxonomy and references, unique IDs, retrieval index/regression tests, hypothesis planner regression, official MCP SDK STDIO regression, full pytest suite, Ruff lint and format, strict Mypy, template validation, package-resource synchronization and wheel/sdist validation and outside-checkout smoke.

Pilot 05 remains pending and the formal comparative benchmark remains NO-GO. No real-world discovery claim is made.

## Follow-up gate — Phase 09.6.6

The future contextual applicability gate must:

- Distinguish observed, documented, absent and unknown application capabilities.
- Verify pattern prerequisites before selecting actionable investigations.
- Reuse existing observations, relationships, invariants and planner structures.
- Suppress hypotheses for confirmed incompatible functionality.
- Handle unknown functionality through bounded context discovery.
- Reconsider applicability when new application context becomes available.
- Evaluate cross-domain relevance and catalogs of different sizes.
- Measure unnecessary recommendations and contextual response overhead.
- Preserve spontaneous discovery and exploratory creativity.
- Preserve explicit authorization boundaries.

Phase 09.6.6 is not implemented by this change.
