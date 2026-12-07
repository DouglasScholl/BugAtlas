# Invariant and hypothesis planner evaluation

This offline evaluation compares the prior catalog-only `HeuristicEngine` with
the Phase 09.4.6.3 planner on identical fictional inputs. Development fixtures
are in `development_cases.json`; separately authored held-out cases are in
`held_out_cases.json`. `negative_cases.json` covers contexts where ready
hypotheses should be withheld or downgraded, including exclusions, conflicting
facts, unknown rules, weak oracles and unsupported invariants.

Run from the repository root:

```sh
uv run --locked python scripts/evaluate-invariants.py --output evaluation/invariants/report.json
```

The evaluator reports candidate availability, grounding, oracle provenance,
variation types, duplicate candidates, exclusion violations, repeatability,
estimated setup and verification effort, serialized candidate payload size and
planning latency. Candidate IDs and ordering are checked across repeated runs.
Metrics are structural checks against the fixture labels and deterministic
implementation signals, not calibrated defect probabilities. The previous and
new candidate counts use the same fixture inputs; their counts alone do not
measure usefulness or defect discovery.

The current Linux CPython 3.12.14 run reports a previous and new median of 5
candidates, 100% labeled-family availability and contextual grounding, 0
duplicate candidates, 0 explicit-exclusion violations and deterministic
results. Candidate oracle provenance counts are 36 catalog-rule, 34
observed-relationship, 6 stated-requirement and 4 exploratory. All nine
variation kinds appear. Median estimated setup plus verification is 2 units;
median candidate payload is 16,526 bytes and maximum is 19,967 bytes. Median
planning latency is 25.146 ms. Two variation assumptions are explicitly
disclosed in the fixture output. Every case stores concrete observation records
and structured dimensions directly in its JSON fixture; the evaluator uses the
expected-family label only to score output and never reads invariant
prerequisites to construct its inputs.

These results describe only the supplied fictional development and held-out
fixtures on this runtime. They do not show real-world defect discovery gains,
production reliability, or cross-platform performance. Hosted operating-system
and Python-version jobs remain necessary for compatibility evidence.
