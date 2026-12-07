# Invariant and hypothesis planner

Phase 09.4.6.3 adds reusable Python services that combine the existing catalog generator with the session observation model. It creates investigation candidates. It does not execute steps or report a defect.

## Entry points and sources

`bugatlas.invariants.evaluate_invariants(observations, relationships)` is a pure deterministic service. `bugatlas.input_variation.plan_variations(dimensions, ...)` creates bounded input examples. `bugatlas.hypothesis_planner.HypothesisPlanner.generate(...)` composes results from three sources:

1. **Catalog** — delegates to the existing `HeuristicEngine`. The original `Hypothesis` representation and catalog result are preserved; the plan adds a reference ID and investigation envelope.
2. **Relationship** — proposes a focused comparison from a cited functional relationship, with its observation and relationship IDs.
3. **Invariant** — checks the registered invariant families against applicable structured relationship kinds and required observation kinds.

For stored session data, call `generate_session_hypotheses(planner, session_service, session_id, query)`. `SessionService.observation_snapshot` reads the session revision, fixed charter, target scope, observations and relationships inside one SQLite transaction. The helper intersects caller allowlists with session scope and carries exclusions into the catalog query and authorization constraints. It does not add MCP tools or browser dependencies.

The output envelope records source, state, stable ID, objective, cited records, failure mechanism, applicability, prerequisites, procedure, variation plan, expected relationship, oracle provenance and uncertainty, effort estimate, evidence, authorization constraints and explainable ranking signals. Catalog hypotheses remain available through the existing schema. Candidate IDs use stable SHA-256 fingerprints over source, mechanism and record references.

## Invariant definitions and applicability

The registry covers:

| Family | Structured relationship | Example oracle basis |
| --- | --- | --- |
| Data consistency across views | `shared_data` | Compare the same entity and attribute after the stated save/refresh. |
| Derived value consistency | `derived_calculation` | Independent calculation from observed inputs and a stated formula. |
| Boundary enforcement | `business_constraint` | Explicit structured boundary plus a stated acceptance rule. |
| Persistence | `cross_feature_persistence` | Read the same entity after save and reopen/reload. |
| Reversibility | `operation_sequence` | Paired operation and inverse, with side effects scoped by requirements. |
| Idempotency | `operation_sequence` | Repetition is normative only when the source says idempotent/repeat-safe. |
| Equivalent operation consistency | `shared_data` or `operation_sequence` | Compare paths only when they express the same intent on comparable state. |
| Operation ordering | `operation_sequence` | Compare sequences only when equivalence or intended final state is stated. |
| State transitions | `state_dependent_operation` | Compare against an explicit transition rule. |
| Dependent attribute updates | `dependent_attribute` | Compare source and dependent values against a stated dependency rule. |
| Parent-child consistency | `parent_child` | Compare an identified child's parent with the stated lifecycle rule. |
| Workflow data transfer | `workflow_transfer` | Compare transferred fields with the observed source and stated mapping. |
| Recovery after interruption | `operation_sequence` | Requires a recovery expectation and separately authorized safe interruption. |

Applicability is `ready`, `conditional`, `context_discovery`, or `inapplicable`. The engine only considers a family when the cited relationship kind and its required observation kinds are available. Missing facts produce a discovery prerequisite. Unknown, inferred or hypothetical evidence lowers applicability and oracle strength. Explicit exclusions suppress candidates. Unsupported families and inapplicable relationships are returned with reasons.

`ready` means the candidate is sufficiently grounded for human review. It is not a defect finding and does not override the session charter. An observed relationship is an exploratory oracle unless a requirement is cited. Only `stated_requirement` provenance makes a normative comparison. Observed examples do not establish universal behavior.

## Systematic variation (IMP-026)

The planner uses structured `InputDimension` values, boundaries, equivalence classes and operation sequences. It emits representatives, explicit valid/invalid classes, boundary values, adjacent integers around stated minimum/maximum markers, a bounded pairwise sample, observed states, alternate sequences and relationship-based metamorphic comparisons.

Adjacent integer cases disclose the assumed step of one and ask the user to confirm unit and precision. Unknown constraints produce discovery notes; no numeric limits are invented from prose. Metamorphic output states that expected direction still needs a product rule. Every variation and candidate list has a bound, deterministic ID and duplicate check. Setup and verification step counts are estimates from the planned examples, not measured runtime. A single passing value covers only that example.

The pairwise planner emits up to two representatives per dimension pair and uses the remaining execution budget. `pairwise_bounded` signals that some pair sample was produced; it is not a claim of complete pairwise coverage.

## Fallback, ranking and limits

Catalog misses do not stop observation-based planning. Sufficient cited relationships produce relationship or invariant candidates. Partial observations without links produce short, concrete context-discovery suggestions based on the observed record type. Empty context asks for one concrete feature, operation, state/value or requirement. The engine does not fabricate a product feature to fill the list.

Candidates are deterministically deduplicated by normalized failure mechanism and cited conditions/records. The planner prioritizes applicable candidates, strong provenance, contextual grounding and variation availability, penalizes previously investigated IDs, then uses stable source and ID ordering. Scores are transparent ranking signals, not calibrated probabilities of defects. Catalog rule ranking remains unchanged and is returned separately in the compact result.

The default result follows `HypothesisQuery.limit`, caller budgets are clamped to 1–50 candidates, each variation plan is capped at 64 cases, and serialized candidate records are bounded to 192 KiB. Lower-ranked omitted items, unsupported invariants, context suggestions and inapplicable reasons remain visible within the bounded response.

## Authorization and evidence

The session helper reads the fixed charter and scope in the same revision-consistent snapshot as observations. It intersects requested catalog allowlists with authorized components and operations, filters each cited observation against its target's own component and operation scope, and drops relationships that cite out-of-scope observations. For authored catalog lookup, it sends only taxonomy-recognized scope terms; custom but authorized terms remain on session observations and relationship/invariant candidates instead of causing catalog enum errors. It also carries target, operation and condition exclusions into the plan. Candidate language cannot authorize additional work. Ordinary synthetic record setup is only appropriate in the explicitly authorized test environment; deletion, external effects and controlled interruptions need separate explicit authorization. The planner never opens evidence handles, drives a browser, or confirms defects.

## Evaluation and limitations

Run:

```sh
uv run --locked python scripts/evaluate-invariants.py --output evaluation/invariants/report.json
```

Development and held-out fictional fixtures are separate. The offline comparison passes the same `HypothesisQuery` and observation descriptions to the previous catalog generator and to the new planner. Labels identify intended invariant families, not defects. The report measures candidate availability, family matching, grounding, oracle provenance, variation kinds, duplicates, exclusions, deterministic output, estimated setup/verification count, serialized bytes and local latency. Negative fixtures require no ready result for empty and excluded context.

The fixture judgments are author-written and have not had independent semantic review. The results do not show real-world defect discovery improvement. Latency is a local single-process measurement. The planner cannot decide product-specific requirements, verify evidence, infer hidden business rules, or estimate real execution time. Future adaptive planning remains Phase 09.4.6.5.
