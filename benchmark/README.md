# Benchmark preparation contracts

This directory defines a reproducible, model-independent comparison protocol and
versioned result contracts. It contains only independent fictional examples. It does
not contain evaluator data for an application, and its helpers validate records only:
they do not launch an agent, browser, MCP server or evaluator.

The existing [evaluation suites](../evaluation/) validate BugAtlas structure and
authored fictional behavior. This protocol is for a later controlled comparison of
functional QA agents. Keep the third exploratory pilot in
[`docs/THIRD_PILOT.md`](../docs/THIRD_PILOT.md) separate from all formal results.

## Documents

- [Experimental method, isolation and reproducibility](protocol/METHODOLOGY.md)
- [Defect adjudication workflow](protocol/ADJUDICATION.md)
- [Metric definitions and aggregation](protocol/METRICS.md)
- [Contract map and handling rules](protocol/DATA_CONTRACTS.md)

## Contracts and validation

[`schemas/contracts.v1.schema.json`](schemas/contracts.v1.schema.json) defines the
versioned contracts for benchmark definitions, application environments, arms, run
manifests, raw agent reports, investigations, evidence, submitted findings, evaluator
ground truth, adjudications, validated run results and aggregate summaries. Each object
uses `contract_version: "1.0.0"` and a `record_type`. Optional or unavailable numeric
values use a tagged measurement (`measured`, `unavailable` or `not_applicable`); zero
is a measured value and is never a stand-in for missing telemetry.

[`validate.py`](validate.py) checks each JSON Schema and cross-record references,
including run/arm consistency, evidence ownership, adjudication consistency and the
one-known-defect-per-run rule. It intentionally stops short of scoring, report
generation or running an experiment. The fictional bundle exercises all three arms:

```sh
python -m pytest --no-cov -q tests/unit/test_benchmark_contracts.py
```

The fictional examples include a zero-finding Control report, a Skills Only report
with one inconclusive claim and one independently confirmed novel claim, and a Full
BugAtlas report with one known defect plus a duplicate symptom. Every value and label
is invented for structural testing.

Schema validation depends on the project's existing development dependency,
`jsonschema`; no runtime dependency is added.

## Scope limits

Do not run formal trials as part of this preparation phase. Do not access application
solutions, seeded defect triggers, prior findings, source code or real evaluator
records. Production ground truth must be frozen before a later formal run and stored
outside this repository, installed BugAtlas packages, skill references and every
agent-accessible workspace. The repository's evaluator-only fixture is fictional and
exists solely to test the contract.

No dashboard, full evaluator, analytics engine, BugAtlas runtime change or skill change
is included. The five executions per arm are a preliminary descriptive proposal, not a
statistical power guarantee. Later preparation should independently review the protocol
and the synthetic fixtures before any benchmark authorization is considered.

## Planned subsequent preparation phases

- **Phase 09.5-P2:** only after a separate authorization, design a minimal run-collection
  workflow and restricted storage/access plan; review handling of real target materials
  with the application owner. This phase does not begin here.
- **Later execution phase:** only after a distinct go/no-go decision, freeze the final
  task, environment, arms, ground truth, reviewers and analysis plan before the first
  agent run. Trials, adjudication and comparison remain outside this preparation change.
