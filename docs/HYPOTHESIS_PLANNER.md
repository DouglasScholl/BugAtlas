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

## Pattern capability prerequisites

Catalog patterns may declare open-vocabulary `applicability.required_capabilities` in
addition to existing component, operation, condition and domain facets. Retrieval ranks
matches without treating score or lexical similarity as proof of a capability; each result
reports prerequisite status separately. Before a catalog hypothesis becomes an actionable
planner candidate, the existing `HeuristicEngine` applies structured requirements from its
source patterns using target-scoped `Query.capability_evidence`.

Observed or documented capabilities satisfy a requirement. A confirmed absence marks the
hypothesis incompatible; explicit out-of-scope evidence remains controlling. Unknown or
inferred prerequisites remain conditional or request context discovery. Conflicting
grounded claims remain unresolved, with evidence provenance retained in compatibility
details. `ObservationDraft(kind="feature")` can carry an explicit
`capability_status`; ordinary feature observations map observed and stated requirements to
their respective evidence strengths. The session workflow reuses revision-consistent
observations and target IDs when planning again, so new evidence can change a later plan.
Capabilities never grant execution authorization, and requirements are never inferred from
a catalog pattern.

`ready` means the candidate is sufficiently grounded for human review. It is not a defect finding and does not override the session charter. An observed relationship is an exploratory oracle unless a requirement is cited. Only `stated_requirement` provenance makes a normative comparison. Observed examples do not establish universal behavior.

## Systematic variation (IMP-026)

The planner uses structured `InputDimension` values, boundaries, equivalence classes and operation sequences. It emits representatives, explicit valid/invalid classes, boundary values, adjacent integers around stated minimum/maximum markers, a bounded pairwise sample, observed states, alternate sequences and relationship-based metamorphic comparisons.

Adjacent integer cases disclose the assumed step of one and ask the user to confirm unit and precision. Unknown constraints produce discovery notes; no numeric limits are invented from prose. Metamorphic output states that expected direction still needs a product rule. Every variation and candidate list has a bound, deterministic ID and duplicate check. Setup and verification step counts are estimates from the planned examples, not measured runtime. A single passing value covers only that example.

The pairwise planner emits up to two representatives per dimension pair and uses the remaining execution budget. `pairwise_bounded` signals that some pair sample was produced; it is not a claim of complete pairwise coverage.

## Fallback, ranking and limits

A catalog pattern reaches the plan in one of three ways. A reviewed `applicability.direct` recipe on the same component and operation. An observed reading that names the pattern's mechanism (`catalog_discovery.mechanism_match`), offered as context discovery. Or retrieval anchoring: the planner searches the catalog with the target's newest grounded readings; a pattern that is applicable, scores at least 75, and shares at least two distinctive word stems with the readings (the reading's own component and operation words, generic words and plain function words do not count) can be anchored to an observed reading of a surface it covers. Only affirmative clauses count: a clause with a denial (`no`, `not`, `não`, `sem`, `nenhum`, contractions such as `aren't`) or doubt (`maybe`, `talvez`) adds no stem, and Portuguese words are read through a curated concept vocabulary (`reading_terms`, e.g. `diálogo` → dialog, `português` → language, locale), so a Portuguese reading and its English equivalent share the same stems. The anchor is the reading of that surface that shares the most of those stems with the pattern (newest first on ties), never simply the newest reading; with no supporting reading on the same target there is no anchor, and when the words come from another reading of the target that reading is cited too (at most two citations). At most three patterns qualify per target. Such a candidate cites its readings and uses evidence-only steps that quote the pattern's documented expectation as the comparison basis, never the pattern's authored exploration (which can need operations the session did not authorize). It passes the same authorization, domain, locale, presumption and capability gates as a recipe. It is `ready` when its required capabilities are evidenced and `conditional` otherwise. A required capability counts as observed when one affirmative clause of a grounded reading on the same target names every word of it (Portuguese concepts included); denial, doubt and contractions are clause-scoped ("mostra contagem por faceta, mas não permite edição" names facet counts), and negative capabilities (`non_...`, `no_...`) are never inferred. The retrieval text keeps the newest readings within 1,000 characters (each reading clipped to a quarter), so a long old reading cannot push out a recent one. `ready` for such a candidate means every operation of its scope is authorized and observed and its required capabilities are evidenced: the evidence-only check can be run now, without any further permission. The readings are also held against the pattern's own terms (`applicability_readings`, TASK-081C): each part of `applies_when` is confirmed by an affirmative clause, denied by a clause saying the thing does not exist ("não existe rascunho separado", "does not keep drafts"; a denied action such as "não permite alterar o horário" denies nothing), or left open; doubt never confirms, and contradictions follow the newest revision unless the other side has stronger provenance. A denied part, or an exception (`does_not_apply_when`) whose every distinctive word one affirmative clause carries, drops the pattern; a part left open beside a confirmed part keeps a retrieval offer `conditional`. Names given to records ("a template named 'Refund request'", "o modelo 'Solicitação de reembolso'") are labels, not evidence, and never add stems (`reading_terms.unnamed`); quoted controls ("the 'Refund' button") and quoted messages still do. `hypothesis_planner.PLANNER_TRACE` is a development-only funnel trace (None in normal use; `evaluation/task081b/funnel.py` sets it). In the value model, a catalog candidate anchored to one reading (it carries a fact key) is grounded like domain knowledge about an observed capability and uses its pattern's default risk for significance.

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

The fixture judgments are author-written and have not had independent semantic review. The results do not show real-world defect discovery improvement. Latency is a local single-process measurement. The planner cannot decide product-specific requirements, verify evidence, infer hidden business rules, or estimate real execution time.

## Adaptive planning and recorded variation outcomes (Phase 09.4.6.5)

The existing planner is followed by one deterministic adaptive ranking pass in
`explore_next`; this is not a competing planner. The pass uses persisted investigation
lineage, outcomes, executed variation IDs, scoped observations, candidate source, oracle
provenance, estimated effort and the agent-reported remaining interaction budget.

Strategies label why a candidate was selected: explore functionality, investigate a
relationship, vary conditions, increase depth after a prerequisite change, verify a
suspected defect, compare equivalent operations, or switch to another available source.
Scores and selection reasons are ordering signals, not calibrated defect probabilities.
A pass applies only to executed variation IDs. Unexecuted proposals remain available.
Suspected outcomes yield focused reproduction. Blocked candidates stay suppressed until
a newer observation shares the cited target and operation scope. Planned and in-progress
work is not recommended again.

Generated investigations persist up to 64 variation IDs, their kind and input dimensions,
candidate lineage, and cited relationship IDs. Existing outcome writes store executed IDs,
so `proposed`, `executed`, `passed`, `failed`, `blocked`, `inconclusive` and `untested`
states can be recovered after process restart. Legacy free-text variation reports still
count as agent-reported execution but cannot be assigned to a specific dimension. Values
remain generic; the planner does not force exhaustive testing.

Candidate effort is an estimate in ordinal units (low/medium/high = 1/3/6). The requested
shortlist limit is honored up to 20 and defaults to three. If the agent reports a remaining
interaction budget, the selected candidates fit their aggregate estimated effort where
possible. This does not observe browser or Playwright calls. Storage/revision limits,
session planning limits, and agent-reported execution budget remain distinct; MCP
administrative calls are not browser interactions. Continuing work requires caller
authorization.

## Multidimensional coverage

Existing opportunity metrics are preserved. `Coverage.dimensions` adds independent
denominators; no combined percentage is produced:

| Dimension | Denominator | Evidence and limitation |
| --- | --- | --- |
| `observed_feature` | Explicit applicable registered opportunities | Matching non-excluded observations; unknown features outside the registered scope are not counted. |
| `entity_operation` | Explicit applicable registered opportunities | Opportunities linked to finished investigations; does not enumerate all entities or operations. |
| `functional_relationship` | Persisted observed relationships | Relationships cited by finished generated investigations. |
| `failure_mechanism` | Persisted investigations | Finished outcomes over registered investigations, not all possible mechanisms. |
| `executed_variation` | Persisted generated proposals plus legacy reported cases | Matched outcomes per ID; legacy labels cannot be assigned to dimensions. |
| `hypothesis_evaluation` | Persisted generated hypothesis investigations | Finished outcomes; unregistered or omitted candidates are excluded. |

Each dimension carries numerator, denominator, applicability, evidence and limitations.
Targets with no non-excluded observations appear in `unknown_areas`. These measures
describe recorded session evidence, not complete application coverage.

Fictional development and held-out comparisons can be reproduced with
`uv run --locked python scripts/evaluate-adaptive-planning.py`; see [evaluation notes](../evaluation/adaptive/README.md).
The offline results are structural and do not establish improved defect discovery.

## Contextual suggestions (routine-3)

`HypothesisPlanner(engine, contextual=True)` suggests only what the saved facts point
to. It reads them against `knowledge/symptoms/` and offers a pattern when a recipe's
signs are all affirmed; a denied, corrected or already verified fact offers nothing.
A domain rule needs its named `signs`, compound evidence of its own or a surprise in a
fact it cites. Shared rare words are the fallback when no symptom was recognized.
The symptoms are not part of the index; restart the server after editing them. The
other profiles keep the structural plan. Measured limits: [TASK-083 review](TASK_083_REVIEW.md).
