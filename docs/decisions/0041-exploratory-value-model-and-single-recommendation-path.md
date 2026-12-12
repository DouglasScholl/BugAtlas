# ADR 0041 — Exploratory value model and a single recommendation path

- Date — 2026-12-11.
- Status — `ACCEPTED` for R4 (TASK-052), pending PR review.

## Context

Recovery R2 (section 5.2) diagnosed that session ranking over-recommended basic catalog
checks, double-counted effort, and filtered the shortlist cumulatively against the
remaining budget. R4 reproduced each problem before changing ranking.

- **Catalog dominance.** Direct catalog recipes scored `62 + relevance × 0.26` (up to
  92), above relationship candidates (55) and most invariants. Basic read/sort/filter
  checks therefore filled the top three ahead of relational work.
- **Low-effort preference.** `adapt_plan` added +3 for low effort and −5 for high effort.
  The checkpoint path then added `COST_PENALTY` and `EFFORT_POINTS` for the same effort,
  plus a further short-budget penalty: effort was counted three times.
- **Cumulative budget filter.** `adapt_plan` added every selected candidate's effort to a
  running total. A shortlist of alternatives was treated as a plan to execute all of
  them, so a feasible medium candidate disappeared after one low selection. Some
  budget-3 development fixtures received an empty shortlist.
- **Competing mechanisms.**
  - Routine `explore_next` sorted ready candidates first.
  - Legacy `explore_next` used the adaptive order.
  - Checkpoints and `suggest_next_investigation` ranked coverage opportunities and
    catalog proposals with a separate point system.

  Equivalent state could produce contradictory "next" advice.
- **Weak novelty.** Diversity applied only inside one shortlist. Executed investigations
  never lowered a family's priority, and nothing limited repetition across rounds.

## Decision

### One recommendation path

`bugatlas.recommendation` composes the existing components: Retrieval → HeuristicEngine →
HypothesisPlanner → AdaptivePlanner → ranked shortlist. It creates no candidates. Its
callers are:

- **Routine `explore_next`** calls `recommendation.shortlist`.
- **Legacy `explore_next`** calls `candidate_plan` and `rank`.
- **Checkpoints, session recommendations and `suggest_next_investigation`** go through
  `SessionService._ranked`, which calls `recommendation.shortlist`. The results are
  projected as `investigate` recommendations with their `hypothesis_id`, in the
  shortlist order, and they replace the opportunity and catalog proposals.

Lifecycle recommendations stay: `resume`, `missing_evidence`, `reproduce`, `clarify`,
`discover` and `stop`. Without a planner, or when the catalog fingerprint differs, the
previous opportunity suggestions remain the fallback. Coverage and session history
reach the ranking through the session export.

Because greedy selection is prefix-stable, shortlists of different limits agree on
their common prefix. An integration test checks that checkpoint and routine orders match.

### Exploratory value model (v2)

`V = 0.25·S + 0.20·G + 0.15·R + 0.15·O + 0.10·E + 0.15·N`, and `priority = 100 · V ·
effort multiplier`. The effort multiplier is 1.00 for low, 0.95 for medium and 0.88 for
high. Scores are explainable ranking signals, not defect probabilities, and every
candidate lists its six factors in `ranking_signals`.

The factors are implemented as follows (`bugatlas.value_model`):

- **S, functional significance.**
  - By operation class: business state change 0.9, persistence across features 0.8,
    read/search/filter 0.4, sort/navigate/display 0.3.
  - By relationship kind or invariant family: calculation and state change 0.9;
    persistence and consistency 0.8; boundary validation 0.6.
  - +0.1 when the target takes part in at least two relationships, and +0.1 when the
    area matches the charter or focus words.
- **G, information gain.** The share of the candidate's target, component, operation,
  condition and relationship dimensions not covered by executed investigations. Add 0.2
  for an observation newer than the last outcome. A suspected-defect follow-up has G = 1.
- **R, relational grounding.**
  - A ready invariant with a relationship scores 1.0; any other invariant with a
    relationship scores 0.8.
  - A relationship candidate scores 0.8.
  - A catalog rule scores 0.5, and a direct catalog recipe scores 0.3.
- **O, oracle strength.** Stated requirement 1.0, observed relationship 0.7, catalog rule
  or pattern 0.6, exploratory 0.3. A suspected-defect follow-up has O = 1.
- **E, evidence availability.** Ready 1.0, conditional 0.5, context discovery 0.2.
- **N, novelty.** `0.5^n`, where `n` counts executed investigations in the same family
  (component × operation class). It regains +0.25 when a newer observation touches the
  same target and component.

Selection and its constraints:

- **Greedy selection.** Selection is greedy with ×0.85 per already selected candidate of
  the same family and ×0.90 per candidate of the same source.
- **Budget.** Each candidate is checked against the remaining interactions on its own:
  1 unit for low, 3 for medium, 6 for high.
- **Unsupported conditional work.** It never precedes executable work. A non-ready
  candidate whose oracle is a stated requirement or an observed relationship counts as
  supported and competes by value, with E discounting it. A non-ready candidate resting
  on catalog or exploratory expectations is listed after all executable or supported
  work.
- **Basic checks** are direct catalog recipes whose operations only read or present
  data. At most one appears in the top three while non-basic alternatives exist. A
  basic check is kept or promoted when:
  - it establishes a prerequisite of a higher-value conditional candidate on the same
    target and component, whose stated prerequisite names one of the check's
    operations (at most one check is promoted per conditional candidate);
  - only low effort fits the budget; or
  - no alternative exists.

  `explore_next` reports the basic checks beyond the shown shortlist as
  `deferred.basic_checks`.
- **Anchoring before selection.** Routine `explore_next` and checkpoints show only
  candidates with an authorized surface, so only those take part in their selection
  and the cap and tiers apply to the set that is shown. Legacy `explore_next` also
  lists unanchored candidates, so it ranks all of them. In routine and checkpoints,
  unanchored candidates are listed after the selection, still counted as
  `deferred.unanchored`, and never anchored by ranking.
- **Repetition limit.** After three consecutive executions in one family, that family
  is demoted ×0.5 while another family is available.

`adapt_plan(ranking_model=...)` keeps the preserved v1 function, `adapt_plan_v1`. The
internal switch `BUGATLAS_RANKING_MODEL=v1` restores it in `explore_next` for
comparison and rollback, with routine ranking again unbudgeted as before R4. It does
not restore the pre-R4 checkpoint scoring: checkpoints keep the single path and the
single effort multiplier under either model.
This switch is not a public contract and never changes authorization, scope or
candidate content.

### Checkpoint effort

Checkpoint priorities apply effort once, through the same multiplier. The contribution
appears as `execution_effort`, and priority still equals the sum of contributions. The
short-budget penalty is replaced by per-recommendation feasibility. New product work
(`investigate`, `underexplored`, `hypothesis`) whose estimated interactions exceed the
remaining budget is dropped; lifecycle advice about existing investigations (`resume`,
`missing_evidence`, `reproduce`) is kept. A `stop` recommendation is returned when
nothing fits.

The opportunity and catalog suggestions are a fallback only when there is no
authoritative shortlist: no planner, a changed catalog fingerprint, a planning failure
(for example an unreadable knowledge index), or no observed application context for the
planner to work from. An empty shortlist otherwise means there is nothing to
recommend, as `explore_next` reports.

## Deviations from R2

- **Unsupported conditional work.** R2 did not define it. R4 uses the oracle basis,
  because a strict ready-first order buried context-discovery invariants that rest on
  stated requirements below generic catalog checks. Labels on the development fixtures
  showed this. The reserved fixtures were evaluated after the model was frozen, and
  re-run once after the review fixes, which were correctness fixes and not tuning
  (see `evaluation/phase-r4/README.md`).
- **Repetition limit.** R2 states it as a gate. R4 implements it as a ranking rule,
  because novelty decay alone did not prevent four-round runs.
- **Gate links.** They come from records only: the conditional candidate is on, or
  cites an observation on, the basic check's target and component, and a stated
  prerequisite names one of the check's operations. Generic "verify" wording is not a
  link. No relationship or capability is invented.
- **Observational oracles.** R2 listed "observational" at 0.5. The planner has no such
  provenance, so it is not used.

## Consequences

- R4 adds no new MCP tool and no schema field. `deferred` already accepted any key with
  an integer value. Routine response sizes changed by under 1% (see
  `evaluation/phase-r4/README.md`).
- Checkpoints now run the candidate planner. This is the planning cost that
  `explore_next` already paid.
- The adaptive-planning evaluation now counts per-candidate budget violations. The old
  cumulative count is kept as `shortlist_total_exceeds_budget`, for information.
- Offline evaluation over fictional fixtures does not establish real-agent productivity.
