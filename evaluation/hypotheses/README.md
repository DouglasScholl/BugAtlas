# Phase 06 offline hypothesis evaluation

The [44 scenarios](cases.json) contain 14 development cases and 30 held-out cases. Each has a
stable ID, context, objective, expected mechanism, eligible knowledge, relevant conditions,
prerequisites, ambiguity and structured judgment criteria. The labels come from the
implementation author. Independent QA review is pending.

| Cases | Subjects |
| --- | --- |
| HGEN-001–008 | Dependency changes, configuration, filtered edits, persistence, pagination, date boundaries and numeric locale |
| HGEN-009–016 | File exchange, draft cancellation, historical representations, recovery, coordinated edits and missing values |
| HGEN-017–024 | Parent and child identity, workflow prerequisites, cross-view freshness, restore, pricing and time-zone rules |
| HGEN-025–032 | Response order, draft resume, bounded repetition, scoped export, filter counts, accessibility, decision precedence and recovery |
| HGEN-033–044 | Incomplete and empty context, explicit exclusions, unsupported facts, conjunction blockers, equivalent ordering, known hypotheses, untrusted observations and budgets |

## Evaluation procedure

```sh
uv run --locked python scripts/evaluate-hypotheses.py --scale --output evaluation/hypotheses/report.json
uv run --locked python scripts/evaluate-hypotheses.py --smoke
```

The evaluator validates fixture references and runs three arms with the same case input and
result limit. Static retrieval returns catalog patterns as usual, then supplies its compact
pattern scores to the offline unconstrained arm. The unconstrained arm ranks every authored
variant by overlapping components and operations, its supplied condition, and its best
retrieval source. It applies no admission gates. Its output is restricted to offline
evaluation. The contextual engine applies scope and compatibility, uses both retrieval
signals, deduplicates, and limits the candidate, shortlist and result pools. CI runs a
deterministic smoke sample, validates every fixture and avoids timing thresholds.

| Metric | Calculation and limits |
| --- | --- |
| Label hit rate | Share of labeled cases with at least one hit. Static uses judged pattern IDs. Combination arms use the expected rule, mechanism and condition. These are related relevance proxies with different units for static and combined results. |
| Compatibility and scope | Share that pass the reference gate and share explicitly out of scope. A conditional or insufficient result can pass admission while still requiring information. Report full compatibility separately and count independently labeled prohibited rules. |
| Duplicates and diversity | Compare structural mechanism, component, operation and condition keys. Static uses pattern IDs. Compare mean mechanism and category counts per case. |
| Provenance and assumptions | Check required type-specific identifiers. Verify that generated fact statuses match input, and that proposals are labeled as conditions. This catches structural provenance errors. It cannot verify semantic unsupported assumptions in wording. |
| Compositional novelty | Share of combination footprints for which no linked pattern declares all components, operations and condition together. Useful novelty depends on an independent reviewer. |
| Efficiency | Count candidates examined, accepted, rejected, produced and collapsed. Measure elapsed wall time and compact UTF-8 JSON bytes. Unconstrained timing includes the static lookup it reuses and its own scoring. Ranking time excludes lookup and rendering. Payloads differ across arms. |

The [measured report](report.json) records case- and split-level results, synthetic scaling,
runtime, and output size. The [CLI examples](examples.json) contain actual generated
hypotheses and outcomes from fictional contexts. These comparisons use the rule gate for
mechanical adjudication. Relevance, unsupported assumptions in natural language, useful
novelty, practical investigation quality, and quality of a product-specific oracle need
independent semantic review. Phase 06 executed no application tests and did not measure
defect-discovery effectiveness.

## Measured results

Linux, CPython 3.12.14 and SQLite 3.53.1. All 44 cases ran.
The table summarizes 30 held-out cases, including 25 with a positive label for each arm.

| Arm | Case label hit | Admission precision | Explicit scope violations | Mean mechanisms | Median ms | Median compact bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Static patterns | 88% | — | — | — | 17.72 | 1,708.5 |
| Unconstrained variants | 96% | 59.7% | 39.2% | 4.10 | 17.95 | 1,313.5 |
| Contextual engine | 100% | 100.0% | 0.0% | 3.03 | 11.90 | 5,312.5 |

The engine examined 873 candidates, admitted 224, rejected 649,
and returned 131 held-out hypotheses. 32.1% of returned hypotheses were fully compatible.
There were 0 labeled prohibited-rule hits in the engine and 5 in the ungated arm.
The engine had 100% complete structural provenance, 0 structured signal errors,
0% structural duplicates and 67.9% novel footprints. The ungated footprint rate was
74.0%. The gate removed scope violations and also reduced output diversity in this dataset.

The Phase 09.4.3 retrieval and prerequisite changes were re-run on these same 44 cases and
labels. Held-out contextual-engine admission precision stayed 100% with zero explicit scope
violations; mean mechanisms moved 3.03→2.93 and novel footprints 67.9%→70.2%. Median compact
bytes rose 5,312.5→5,358 and median latency changed 11.782→11.553 ms in the local run. These are small
tradeoffs on author-labeled fixtures, not independent semantic judgments. See the
[Phase 09.4.3 report](../../docs/EXPLORATORY_INTELLIGENCE.md) for full comparison and limitations.

Median engine ranking time was 0.151 ms and median detailed output size was
13,579.0 UTF-8 bytes. Compact and detailed sizes omit the MCP envelope and discovery schemas.

The synthetic 10× run loaded 320 rules in 1214.40 ms. Over nine warm
calls, median generation took 27.10 ms and ranking 8.22 ms.
The cap examined 200 of 510 candidates, collapsed 168 duplicates, and returned
30 of 32 generated candidates in 23,094 compact bytes.
Copies use distinct synthetic rule IDs with identical mechanisms. The scaling result measures bounded processing and deduplication.

Timing uses observation on one machine and is not asserted in CI. Author labels favor concrete
mechanisms represented in the initial catalog and omit legitimate alternatives. The comparison
measures these judgments and explicit constraints. Reviewers should assess practical usefulness
and oracle adequacy on independent cases before relying on the hit rates.
