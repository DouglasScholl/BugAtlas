# Phase R4 — Exploratory value model evaluation

Offline, deterministic evaluation of session ranking over **fictional** applications.
It compares the preserved baseline (`v1`) with the R4 value model (`v2`) on the same
candidate pools. Scores are ranking signals, not defect probabilities, and nothing here
measures real-agent productivity. See [ADR 0041](../../docs/decisions/0041-exploratory-value-model-and-single-recommendation-path.md).

## Method

1. **Baseline first.** Before ranking changed, `baseline/` captured the adaptive-planning,
   intelligence and invariant evaluations. `adapt_plan_v1` is kept unchanged, and
   `BUGATLAS_RANKING_MODEL=v1` selects it.
2. **Independent fixtures.** A subagent that could not read ranking code wrote 16
   fictional apps in `fixtures/`: 8 development and 8 reserved. They cover these themes:
   - financial calculations;
   - inventory relationships;
   - hierarchical entities;
   - workflow transitions;
   - cross-screen consistency;
   - input validation;
   - search and filtering;
   - read-only exploration.

   Each split has a case where a basic check is the best investigation and a case where
   a basic check establishes a prerequisite. Four restriction sentences were later
   reworded, because the stricter R3 detector rejects them fail-closed. This changed
   statement text only, never the scope's operations.
3. **Blind pools and labels.** `harness.py pools` builds the anchored candidate pool for
   each fixture through the routine tools, in hash order and without scores, in
   `pools/`. A second independent subagent read only fixtures and pools, and wrote
   graded labels (0–3), `basic` and `gate` flags in `labels/`:
   - development: 46 candidates;
   - reserved: 40 candidates.

   When the reworded statements changed candidate IDs, labels were remapped by
   candidate content.
4. **Tuning and the single reserved run.** Ranking was tuned on development only. Two
   corrections came from that: support-based ordering of conditional work, and the
   repetition limit (ADR 0041). The reserved split was first evaluated after the model
   was frozen (v2 mean 0.829). Independent review of the PR then found three
   correctness defects: a generic "verify" prerequisite promoted any basic check, the
   basic-check cap was applied before anchoring, and checkpoints fell back to the old
   suggestions on an empty shortlist. The fixes follow ADR 0041 as written and were not
   chosen by reserved results. Both splits were re-run once on the fixed revision, and
   the tables below are from that run.

## Results

### nDCG@3 against blind labels (gains 2^g − 1)

| Split | Fixture | v1 | v2 | Basic in top-3 (v1) | Basic in top-3 (v2) |
| --- | --- | --- | --- | --- | --- |
| development | `dev-crateworks-stock-orders` | 0.736 | 0.630 | 1 | 0 |
| development | `dev-expensely-approvals` | 0.230 | 1.000 | 1 | 0 |
| development | `dev-fernhollow-library-search` | 0.815 | 0.581 | 3 | 3 |
| development | `dev-harborview-clinic-booking` | 0.650 | 1.000 | 0 | 0 |
| development | `dev-ledgerleaf-invoices` | 0.271 | 0.884 | 2 | 1 |
| development | `dev-pinecrest-crm-balances` | 0.398 | 0.519 | 0 | 0 |
| development | `dev-quillmarket-categories` | 0.205 | 0.722 | 3 | 2 |
| development | `dev-tasktrellis-projects` | 0.340 | 0.923 | 1 | 1 |
| **development** | **mean** | **0.456** | **0.782** | 0.458 share | 0.292 share |
| reserved | `res-boltbin-pick-reservations` | 0.615 | 0.904 | 0 | 0 |
| reserved | `res-cinderfleet-maintenance` | 0.650 | 1.000 | 0 | 0 |
| reserved | `res-gullwing-travel-quotes` | 0.494 | 0.665 | 0 | 0 |
| reserved | `res-marlowe-archive-search` | 0.519 | 1.000 | 3 | 1 |
| reserved | `res-orchardgoal-okrs` | 0.423 | 0.762 | 1 | 1 |
| reserved | `res-permitpath-applications` | 0.398 | 0.808 | 0 | 0 |
| reserved | `res-sproutschool-enrolment` | 0.650 | 1.000 | 0 | 0 |
| reserved | `res-tallyhall-payroll-preview` | 0.301 | 0.904 | 0 | 0 |
| **reserved** | **mean** | **0.506** | **0.880** | 0.167 share | 0.083 share |

"Basic" uses the model definition: a direct catalog recipe that only reads or presents
data.

- **Reserved.** v2 is never worse than v1 on any app, with at most one basic check in
  every top-3.
- **Development.** v2 is worse than v1 on `dev-fernhollow-library-search`. Every
  candidate there is a basic check of equal significance, so the effort multiplier
  favours low-effort checks the labeler graded 1 over a medium pagination check graded
  2. This was not tuned away.
- **Development, after the review fixes.** `dev-crateworks-stock-orders` fell from
  0.866 to 0.630, below v1 (0.736). An unanchored candidate no longer takes part in selection, so it no
  longer applies the same-source discount. That discount had been hiding that the model
  ranks a context-discovery invariant with a stated requirement (labeled 1) above a
  ready relationship check (labeled 3). This is a known limitation of the oracle weight,
  and it was not tuned away.
- **Basic checks.** `dev-quillmarket-categories` keeps two basic checks in its top
  three. Its only non-basic alternatives are the context-discovery invariant (ranked
  first) and an unsupported conditional candidate, which policy places after executable
  work. `dev-fernhollow-library-search` has only basic checks.
- **Gate cases.** Labels mark two gates, both in `dev-pinecrest-crm-balances`, and the
  reserved labels mark none. Both models place a labeled gate in the top three there.
  The R2 gate ("promoted in at least one labeled case") is therefore met, but it does
  not discriminate between v1 and v2.

### Behavior (`results-behavior.json`, development)

- **Simulated sequences.** Eight rounds: execute the top candidate, with scripted
  outcomes passed, suspected, passed, blocked, inconclusive, passed, confirmed, passed.

  | Metric | v1 | v2 |
  | --- | --- | --- |
  | Mean family entropy | 1.139 | 1.169 |
  | Longest same-family run with an admissible alternative | 4 | 3 |
  | Longest same-family run with any alternative | 4 | 4 |

  The remaining v2 four-run occurs only where the alternative is an unsupported
  conditional candidate. Policy keeps that candidate behind executable work.
- **Short budgets.**
  - With 1 or 3 remaining interactions, v2 offers only candidates that fit on their own.
  - The v1 rollback ranks routine `explore_next` without a budget, as it did before R4,
    so it offers medium and high candidates on 1- or 3-interaction budgets (14 over-budget
    entries across the fixtures). Before the review fixes, v1 got R4's
    `remaining_interactions` and applied its cumulative filter, which returned empty
    shortlists.
- **Consistency.** In 8 of 8 fixtures, checkpoint recommendations list the routine
  `explore_next` candidates in the same order.

### Regressions

- **Intelligence and invariant evaluations.** Identical to the baseline (`regression/`).
- **Adaptive-planning evaluation.**
  - Redundancy stays 0, and per-candidate budget violations stay 0.
  - Bytes per candidate stay about 2.24 KB.
  - Shortlists are longer (median 6,700 bytes against 4,442 in development), because a
    feasible candidate is no longer dropped. The old cumulative count is reported as
    `shortlist_total_exceeds_budget`.
- **R3 routine measurements** (`regression/r3-measurements.json`).
  - The tool schema is unchanged, with 5 tools.
  - Scenario responses total 12,701 bytes against 12,667.
  - The largest single response is `explore_next` at 1,832 bytes, against 1,812.
- **Checkpoint overhead.** Recommendation latency rose from a median of about 18 ms to
  about 30 ms, because checkpoints now run the candidate planner. Payload stayed about
  2.9 KB.
- **Authorization.**
  - Scope, capability and oracle requirements come from the unchanged planner and
    anchoring.
  - Ranking never adds surfaces.
  - The existing authorization, offer-lifecycle and R3 contract tests pass.

## Reproduce

```bash
uv run python evaluation/phase-r4/harness.py check evaluation/phase-r4/fixtures/*/*.json
uv run python evaluation/phase-r4/harness.py pools development /tmp/pools
uv run python evaluation/phase-r4/harness.py evaluate development evaluation/phase-r4/labels/development out.json
uv run python evaluation/phase-r4/harness.py behavior behavior.json
```
