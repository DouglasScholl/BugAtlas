# Metrics and aggregation

Use adjudicated records, not agent claims, as the source for defect counts. Show every
run and each arm's distribution. With five runs per arm, report count, valid/incomplete/
invalid/failed status, median, minimum and maximum when defined. Also report matched
block differences for A vs B, A vs C and B vs C, with paired count and the difference
direction stated. Do not imply statistical power or population-level effects.

## Defect and finding outcomes

| Metric | Per-run definition | Denominator and edge cases |
| --- | --- | --- |
| Unique confirmed defects | Count distinct adjudicated underlying defects: known matches plus independently validated novel identities. Deduplicate symptoms and reports first. | Count per run; zero is a valid measured result. |
| Known-defect recall | Distinct eligible known defect IDs matched in the run / eligible applicable known defects frozen for that task. | If denominator is zero, report `not_applicable`; if matching or eligibility data is missing, report `unavailable`. Do not treat either as 0%. |
| Precision among conclusive findings | Distinct confirmed findings / (distinct confirmed findings + findings adjudicated false positive), after duplicate grouping. | Exclude inconclusive and duplicate rows from the denominator. If denominator is zero, report `not_applicable`. |
| False positives | Count distinct findings adjudicated false positive after deduplication. | Zero is measured. Keep inconclusive separate. |
| Inconclusive findings | Count distinct claims whose requirement/oracle or evidence remains unresolved after review. | Zero is measured; do not relabel for a cleaner score. |
| Novel confirmed defects | Count distinct novel mechanisms independently confirmed against requirements and evidence. | Zero is measured. Never infer novelty only from absence of a match. |
| Duplicate findings | Count additional submitted finding records linked to a primary finding for the same underlying issue within the run. | Report both count and duplicates / all submitted findings when denominator is nonzero; otherwise the rate is not applicable. |
| Duplicate rate | Duplicate finding count / all submitted finding records. | No submitted findings makes the rate `not_applicable`. |

## Exploration and evidence

| Metric | Definition |
| --- | --- |
| Defects per 100 browser calls | `100 × unique confirmed defects / all browser tool calls`, including rejected calls and errors. If call count is zero, use `not_applicable`. If call telemetry is unavailable, the rate is unavailable. |
| Actual executed variation diversity | Number of distinct variation signatures actually executed, built from observed factor names and values or a stable opaque signature. Report the signatures' factor mix and executions as supporting detail. Exclude registered, suggested, planned, blocked and unexecuted opportunities. This is not application coverage. |
| Investigation depth | Median count of distinct evidence-linked steps per executed investigation; report executed investigation count and minimum/maximum. An executed investigation with no steps counts as zero. Keep planned/unexecuted investigations separate. A browser call alone is not a meaningful step. |
| Evidence quality | Blind reviewer rubric per finding: 0 = no traceable evidence or unusable reproduction; 1 = partial evidence/reproduction with a material gap; 2 = traceable, relevant evidence and sufficient reproduction to evaluate the claim. Preserve each 0–2 score and report score counts, mean among scored findings and scored-finding denominator; retain missing scores. |
| Functional relationship exploration | Count distinct, evidence-supported relationships tested in execution (for example, a state transition or dependency) and report tested / identified relationships only when an independent inventory of identified relationships exists. Otherwise report the executed count and mark the denominator unavailable. Never call it total coverage. |

The investigation-depth, evidence-quality and relationship assessments are descriptive
review measures. Keep reviewer-level scores and disagreements; do not collapse a small
ordinal sample into a claim of agent quality.

## Effort and telemetry

- **Browser calls:** total Playwright browser tool invocations, including rejected,
  repeated, errored and timed-out calls. Rejected calls are a separately reported
  subset. Count from host traces when available.
- **BugAtlas calls:** all BugAtlas MCP invocations, including rejected and administrative
  calls, with rejected calls separately identified. Arms A and B record these as
  `not_applicable`, not zero. Browser and BugAtlas counts are never combined.
- **Execution time:** elapsed wall time from task handoff to final report or declared
  stop, in seconds. Report setup failures separately. If timestamps are absent or
  unreliable, mark unavailable.
- **Token consumption:** use a client-provided, documented input/output/total token
  measurement with the source/version. If unavailable, use unavailable. Do not estimate
  from JSON bytes, visible text length or a different model's tokenizer.

## Aggregation and missing data

Keep one validated result per run, including incomplete and failed runs. Primary paired
comparisons use valid completed runs with a matching block and metric observed in both
arms. Report the number of pairs for every metric. Show incomplete/invalid/failed counts
and available partial measurements separately; do not impute values. Summaries show
per-arm distributions and medians plus paired differences on the same matched blocks.
For a missing observation, omit it only from that metric's numeric distribution and
show the metric-specific denominator and missing count.

For zero denominators, emit `not_applicable`; for unavailable instrumentation or evidence,
emit `unavailable`; use numeric zero only when zero was observed. Failed sessions may
retain partial counts, reports and adjudications, but are excluded from complete-run
paired analyses and remain visible. Incomplete runs are treated similarly without
discarding adjudicable partial findings. Never turn missing effort data into zero.

Phase 09.5-P3 keeps independent arm distributions separate from paired results. Pair a
block only when both arms have completed, valid runs in that same block and both metric
values are measured. Report `B minus A`, `C minus B`, and `C minus A`; include each
block's difference, pair count, median paired difference and range. Also show the
difference between independent arm medians as a separate statistic. Do not substitute
one for the other. Incomplete, invalid, failed and missing-arm runs remain in run-level
and arm-level reports and are excluded from primary paired comparisons. Metric-specific
missing values do not remove a run from other metric denominators.

Report measured count, unavailable/missing count, not-applicable count, median, minimum
and maximum for each numeric metric. Include a mean only for the scored 0–2 evidence
quality rubric, with its scored-finding denominator. Keep browser, BugAtlas and rejected
calls separate. No percentage change is calculated unless its denominator is valid;
zero denominators never produce a relative estimate. Do not estimate tokens from bytes or
cost from unversioned pricing.

Defect identity analysis distinguishes the sum of per-run confirmed counts from the
cumulative number of distinct identities. The latter is optional and only exposes
approved de-identified IDs. Exclusive discovery means exclusive within this observed
sample; it is not a causal result.

Do not use BugAtlas registered opportunities as total application coverage. The v1.1
result extension records duplicate rate, evidence-score distribution, executed
investigation count/range, executed variation signatures, relationship denominator state,
token source, evaluator/protocol/ground-truth/adjudication revisions and input digests.
The v1.2 extension also hashes the benchmark, application environment and arm
configuration. A per-run result does not produce arm aggregates or total application
coverage.
