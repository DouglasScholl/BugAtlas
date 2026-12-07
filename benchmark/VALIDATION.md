# Phase 09.5-P4 integration and validation record

All records in this report are hand-authored fiction. No agent or browser sessions,
human reviewer participation, official benchmark runs or real benchmark truth were
used. Synthetic review decisions are fixtures only and are explicitly not human
reviews.

## Integration trace

`tests/unit/test_benchmark_analytics.py::test_fictional_five_block_lifecycle_through_cli`
builds 15 synthetic run records and invokes `python -m benchmark.cli` as subprocesses
through the real command entry point. It covers this lifecycle:

1. Validate three arm configurations and five matched blocks.
2. Generate the same SHA-256 seeded schedule twice and verify identical bytes; write
   each order and position to all 15 run records.
3. Collect fictional reports, evidence handles, findings, frozen synthetic truth and
   adjudication fixtures into a new restricted-layout store; verify the intake hashes.
4. Prepare an opaque reviewer packet and separate restricted join map.
5. Map synthetic reviewer fixtures back to source IDs. Fixture rationales explicitly
   say that no human review occurred. Validate those fixture decisions.
6. Evaluate all 15 runs with the existing `evaluate_run` implementation through
   `evaluate-bundle`, producing current v1.2 records.
7. Aggregate and compare experimental arms, then produce JSON, CSV, Markdown and HTML.
8. Re-run aggregation to a second path and compare its bytes; check existing output
   paths remain unchanged on conflicts.

The dataset includes four valid runs and one invalid run in arm A, four valid and one
incomplete run in B, and four valid and one failed run in C. The invalid run records a
fictional reset-verification failure; it is retained, not silently replaced. These
statuses make paired denominators visibly differ from run-distribution counts.

The benchmark-focused test selection contains 59 tests and passes in 159.73 seconds.
Coverage is 83% across `benchmark/` (1,496 statements); analytics 87%, evaluator 88%,
CLI 78%, validator 77%, and schedule 100%. This coverage is separate from the installed
BugAtlas runtime package coverage. The subprocess-driven lifecycle verifies real CLI
behavior; subprocess coverage is not attributed to the parent pytest process.

## Manually checked fictional calculations

| Check | Calculation | Expected result |
|---|---|---:|
| Runs | 5 blocks × 3 arms | 15 |
| Statuses | A: 4 valid, 1 invalid; B: 4 valid, 1 incomplete; C: 4 valid, 1 failed | All 15 visible |
| B novel identities | One repeated synthetic identity in each B run | Sum of per-run detections 5; cumulative distinct 1 |
| A known recall | 0 matching known defects / 1 eligible synthetic defect | 0 |
| B precision | 5 confirmed novel / (5 confirmed novel + 0 false positives) | 1 |
| C known recall | 1 matched known defect / 1 eligible synthetic defect per run | 1 per C run |
| C duplicate rate, first block | 1 duplicate / 2 submitted findings | 0.5 |
| C defects per 100 browser calls | 1 × 100 / 8 calls | 12.5 |
| B − A execution time | Eligible block differences `[0, 0, -99, 0]`; block 4 excluded because A is invalid; median of differences | 0 (range −99 to 0; 4 pairs) |
| Independent execution medians | B median `1` − A median `100` | −99 |
| BugAtlas telemetry for A/B | Not present by design | Not applicable, never zero |

The paired median of `0` and the independent median difference of `−99` answer
different questions and are both retained. The fifth B novel report does not imply
five different defects. Failed and incomplete records keep their measured partial
results in descriptive distributions but do not enter a paired comparison that
requires a valid completed run in both arms.

## Representative report preview

> **FICTIONAL DATA — demonstration only; not actual agent performance.**
>
> B detected the same fictional novel identity in five run records: sum of per-run
> detections `5`, cumulative distinct identities `1`.
>
> B minus A execution time: `4` eligible matched blocks; paired median `0` seconds
> (range `−99` to `0`); independent arm-median difference `−99` seconds.
>
> Statuses remain visible: A includes one invalid run, B one incomplete run, and C one
> failed run.

All four generated formats carry the fictional label. JSON contains the complete
machine-readable cohort. CSV includes run metrics and paired rows with formula
protection. Markdown shows arm distributions, paired differences, counts and missing
data. HTML is self-contained with inline CSS/SVG and escaped untrusted values. The
integration output contains no reviewer identifiers, rationale, reproduction details,
frozen oracle criteria or restricted join map. This phase generated reports for tests
and local review only; it did not publish empirical performance results.

## Methodology consistency and limits

| Protocol requirement | Verified implementation | Remaining operator verification |
|---|---|---|
| Matched conditions | Same environment, task and prompt revisions per block; model, version, reasoning effort, host, agent client/version and browser tool version are checked across arms. B and C share skill revision. | Application snapshot contents, account setup and application timing require external evidence. |
| A/B/C capabilities | Contract and validator require Playwright in all arms, skills only in B/C, BugAtlas MCP only in C, and N/A BugAtlas calls/session for A/B. | Inspect actual process tools, credentials, proxy reachability and storage before a run. |
| Randomized order | Versioned schedule operation uses an explicit seed, stable SHA-256 ranking and one pseudorandom permutation per block. Validation checks each run's recorded position. | Freeze the schedule before outcome access and retain the artifact. |
| Browser-call cap | Contract pins 120; counts include rejected and failed invocations; over-budget records require invalid status, reason and code. | Reliable trace collection and call recount must be demonstrated on the actual host. |
| Fresh session and reset | Session IDs must be unique; arm configuration declares a fresh isolated session; immutable app/data revisions are compared. | The current schema cannot prove an external application reset. Capture operator reset evidence before each run. |
| Ground-truth eligibility/freeze | Known matches must use eligible IDs and evidence references; result digests include the truth record. Changes make prior results stale. Truth is not copied into analytics. | Approval, truth quality, access ACLs and pre-run freeze provenance remain human responsibilities. A digest proves bytes represented, not truth. |
| Defect identity | Known IDs and novel IDs deduplicate within a run; eligibility is checked; novel assignment is explicit. Duplicate records must link to a same-run primary finding and cannot add another hit. | Reviewers determine mechanism identity; the evaluator does not infer it from text. |
| Missing/N/A and run status | Tagged values preserve measured zero, unavailable and not-applicable. Invalid, incomplete and failed results remain visible; only valid completed measured pairs enter primary comparisons. | Operators must apply predeclared invalidity rules consistently and preserve partial evidence. |
| Reviewer independence | Two distinct reviewer IDs and a distinct third resolver are checked; disagreements and correction chains are validated. | IDs cannot establish real independence. Arrange separate access and verify human participation outside this tool. |
| Metric denominators | Recall, precision, duplicate rate, call rates, evidence scores and missing telemetry use metric-specific denominators; zero denominators remain N/A. | Review unavailable instrumentation and limitations before interpreting results. |
| Comparison type | Per-block differences use same-block valid completed runs with both measurements. Independent median difference is separately calculated and labeled. | Five blocks remain descriptive; no power or population claim is supported. |

The protocol documents free-text blinding leaks and does not claim the directory layout
is enforced access control. Operators must keep ground truth out of packages, skills,
runtime, CI and agent-accessible workspaces. Evidence references are handles and are
not fetched or authenticated by the CLI.

## Failure and recovery coverage

| Scenario | Guard or evidence |
|---|---|
| Interrupted collection | Intake is staged and renamed on success; injected write failure leaves no partial target. |
| Altered raw report / frozen truth | Intake inventory and `verify-store` reject changed bytes. |
| Stale results or changed adjudication revision | v1.2 recalculation compares source, truth, adjudication and review digests. |
| Duplicate run identities / ambiguous replacements | Bundle IDs and analytics block membership reject repeated identities or multiple runs for one arm/block. |
| Missing reviewer decisions / disagreements | Adjudication validation requires two active reviewers, matching flags and a distinct third decision for resolution. |
| Invalid duplicate relationship | Same-run primary and circular relationship checks reject invalid links. |
| Incompatible cohorts | Aggregation separates condition signatures and rejects contradictory same-cohort configurations. |
| Missing metrics / zero denominators | Metric-specific unavailable/N/A states are retained; zero is only numeric when measured. |
| Over-budget / incomplete / failed runs | Over-budget invalid code is validated; statuses and available partial measures remain in reports. |
| Existing output path / malformed input | Outputs are written via same-directory temporary files and exclusive creation; conflicts preserve existing files. CLI input errors return a diagnostic and nonzero status. |
| Adjudication correction | JSONL history appends a digest-checked linked record; earlier decisions and results remain present. |

## Operator improvement

Before P4, the documented process required one `evaluate` command per run plus manually
editing the bundle's `validated_run_result` array. For 15 runs this meant 15 evaluation
commands and one manual transformation. `evaluate-bundle` delegates every run to the
existing evaluator and writes a validated bundle once. Across the documented 15-run
pipeline, the count falls from 28 to 14 CLI commands (schedule generation included in
both counts), with one fewer manual transformation. See the [runbook](OPERATOR_RUNBOOK.md)
for assumptions and exact PowerShell and shell commands.

## Readiness status

**No-go for official execution.** Outstanding prerequisites remain: the third
exploratory pilot; matching Playwright-only readiness control; approved target and
frozen eligible ground truth; independent reviewers and access-control arrangements;
reliable execution telemetry; and final frozen experimental protocol. IMP-028 remains
separate. The final Agent Skills revision must stay unfrozen until IMP-028 and the next
readiness validation are complete.
