# Benchmark collection and evaluator

This standalone local tool set implements Phase 09.5-P2 preparation and per-run
evaluation, plus Phase 09.5-P3 descriptive aggregation and reporting. It consumes the versioned contracts and explicit human adjudications from
[`benchmark/`](../benchmark/). It does not launch agents, browsers, MCP clients or an
external model. Repository fixtures are fictional. This work does not start the pilot,
official benchmark, or IMP-028.

See the [operator runbook](OPERATOR_RUNBOOK.md) for Windows PowerShell and portable
instructions, the formal go/no-go checklist, access-control responsibilities and the
measured command-count reduction. The [Phase 09.5-P4 validation record](VALIDATION.md)
captures the fictional integration trace, expected calculations, audit findings and
report previews.

## Documents and contracts

- [Experimental method, isolation and reproducibility](protocol/METHODOLOGY.md)
- [Defect adjudication workflow](protocol/ADJUDICATION.md)
- [Metric definitions and aggregation](protocol/METRICS.md)
- [Data contracts and storage boundary](protocol/DATA_CONTRACTS.md)
- [v1.0 source contracts](schemas/contracts.v1.schema.json)
- [v1.1 compatible result extension](schemas/contracts.v1.1.schema.json)
- [v1.2 result provenance extension](schemas/contracts.v1.2.schema.json)
- [v1.3 reproducibility metadata extension](schemas/contracts.v1.3.schema.json)
- [analytics report contract](schemas/analytics.v1.schema.json)
- [Independent reviewer ledger](schemas/reviewer-ledger.v1.schema.json)
- [Randomized schedule record](schemas/execution-schedule.v1.schema.json)

The evaluator keeps collection validation, evidence export, independent reviewer
decisions, final adjudication validation, identity matching, metric calculation and
result validation as separate operations. It counts only explicit adjudicator-approved
known matches and confirmed novel identities. It does not decide whether a claim is a
defect.

The v1.1 result extension adds duplicate rate, investigation count/range, executed
variation signatures, relationship denominator state, token-source provenance and
calculation limitations. The additive v1.2 result extension hashes the benchmark,
application-environment and arm-configuration records as well as the per-run evidence
inputs. v1.0/v1.1 records remain valid source contracts, but Phase P3 requires freshly
evaluated v1.2 results so changed conditions cannot pass as current. Collection records
remain v1.0.

Arm configurations may use v1.3 to record the agent client and version required by the
methodology. Earlier arm schemas remain available for historical records; the validator
requires one consistent configuration revision within each matched block.

The benchmark's `browser_calls`, `bugatlas_calls`, rejected-call and token measurements
retain their existing measured/unavailable/not-applicable contract. IMP-033 server telemetry
is one local source for BugAtlas dispatch events only. It cannot observe host failures before
dispatch, browser/network/console calls, or model token use. Keep independent host/agent
reports and their provenance separate; do not retrofit the telemetry into frozen pilot data
or treat a missing source as zero. See [runtime telemetry definitions](../docs/TELEMETRY.md).

## Local collection workflow

Use a copied fictional or separately authorized JSON bundle as the explicit import
source. The bundle contains benchmark and environment records, run manifests, raw report
strings, investigations, evidence references, submitted findings, ground truth and
adjudications. Arms A and B need no BugAtlas session fields; their contract values are
`not_applicable`. No production ground truth is discovered or imported automatically.

```sh
python -m benchmark.cli validate-bundle --input benchmark/fixtures/fictional_bundle.json
python -m benchmark.cli collect --input benchmark/fixtures/fictional_bundle.json --store /tmp/bugatlas-collection
python -m benchmark.cli verify-store --store /tmp/bugatlas-collection
```

`collect` refuses to reuse an existing store. It writes separate `raw-execution/`,
`reviewer-materials/`, `ground-truth/`, `adjudications/` and `validated-results/`
directories. Raw report text is copied without editing, and intake records receive SHA-256
digests. When available, pass `--reviews reviewer-ledger.json` to `collect` to import the
independent review ledger with final decisions. Evidence artifact references remain
handles to external evidence; import never fetches a path or URL. `append-adjudication` adds a correction to a JSONL history with a
link to the prior decision. It does not replace earlier decisions. Build the active
adjudication input from the latest entry per finding while preserving the full history.

Example:

```sh
python -m benchmark.cli append-adjudication --store /tmp/bugatlas-collection --input correction.json
```

Unix directory and file modes restrict access for the current OS user. This is logical
directory separation plus local permissions, not an access-control service: it does not
create separate user accounts, groups, encryption keys, backups or administrative
policies. Any real benchmark operator must place each directory under separately
approved access controls and record its owner, access list, retention and backup policy.

## Blind review export

Create a reviewer packet and write its join map to a separate restricted path:

```sh
python -m benchmark.cli prepare-review \
  --input benchmark/fixtures/fictional_bundle.json \
  --output /tmp/reviewer-packet.json \
  --join-map /tmp/restricted-join-map.json
```

The export replaces run, finding, evidence, investigation and artifact handles with
opaque IDs; removes structured arm, model, host, session and BugAtlas fields; and keeps
report content, observed/expected behavior, reproduction details and sanitized evidence
references where possible. The join map includes source IDs, arms and original artifact
handles and must stay with the custodian. Structured field checks cannot guarantee
blinding: wording, tool traces or evidence may still reveal the arm. Reviewers must set
`arm_blinded` and write a `blinding_limitations` note for every independent decision.

After reviewers return their ledger using opaque IDs, the custodian resolves its run,
finding and evidence references through the restricted map:

```sh
python -m benchmark.cli map-reviews \
  --reviews opaque-review-ledger.json \
  --join-map /tmp/restricted-join-map.json \
  --output /tmp/source-id-review-ledger.json
```

The mapped ledger stays in the adjudication workspace and is passed to validation and
evaluation. The join map is not shared with reviewers.

## Independent review and adjudication

Two reviewers record separate decisions in a versioned reviewer ledger. Each entry cites
evidence, records blinding status and limitations, and preserves its rationale. A final
adjudication retains the original reviewer IDs and disagreement state. If the reviewers
disagree, a distinct third reviewer record must resolve the decision; if evidence cannot
decide, keep `inconclusive`. Corrections append to the restricted adjudication history.

```sh
python -m benchmark.cli validate-adjudications \
  --input reviewed-bundle.json --reviews reviewer-ledger.json
```

Validation rejects missing or extra adjudications, invalid/cross-run references,
inconsistent known/novel/false-positive/inconclusive/duplicate classifications,
ineligible or repeated known matches, missing duplicate parents, self/cross-run and
circular duplicate links, known/novel identity conflicts, missing reviewer decisions,
contradictory reviewer flags, and absent blinding limitations. Text similarity never
creates a match or confirms a defect.

## Evaluate a bundle of runs

```sh
python -m benchmark.cli evaluate-bundle --input reviewed-bundle.json \
  --reviews reviewer-ledger.json --output /tmp/evaluated-bundle.json
```

The result is a strict `validated_run_result` v1.2 JSON object. Evaluation is
deterministic for the same records and stable IDs. A result contains evaluator and
protocol versions, the ground-truth freeze digest, adjudication revision, SHA-256 input
digests including independent reviewer decisions, metric warnings and limitations. It preserves valid, incomplete, invalid,
failed and zero-defect runs. Missing or inapplicable telemetry remains tagged; it is
never changed to zero. Changed inputs or a result inconsistent with recalculation are
rejected. After a correction, preserve the prior result in the restricted store, use a
new output file, and record the new adjudication revision.

## Fictional metric example

The checked-in three-arm bundle yields these manually calculated results:

| Run | Unique confirmed | Recall | Precision | Other adjudicated outcomes | Defects / 100 browser calls |
| --- | ---: | ---: | ---: | --- | ---: |
| A — Control | 0 | 0 / 1 = 0 | N/A | No findings | 0 |
| B — Skills Only | 1 novel | 0 / 1 = 0 | 1 / 1 = 1 | 1 inconclusive | 100 / 9 ≈ 11.11 |
| C — Full BugAtlas | 1 known | 1 / 1 = 1 | 1 / 1 = 1 | 1 duplicate; duplicate rate 1 / 2 = 0.5 | 100 / 8 = 12.5 |

The C run records 12 BugAtlas calls separately from 8 browser calls. A and B mark
BugAtlas calls not applicable. The fictional token meter records 4,120 tokens for C;
token consumption is unavailable in A and B. This is a contract example, not an agent
trial or comparison claim.

## Integrity and limitations

Collection digests detect changed imported files. Evaluation digests cover the run
manifest, raw report, submitted findings, evidence records, investigation records,
adjudications, frozen ground truth and independent reviewer decisions. Collection hashes
cover the imported files; evaluation hashes use canonical JSON values, so serialization
whitespace alone does not change a result digest. Neither proves the truth of an
observation, authenticity of external artifact handles, reviewer independence, or
correctness of an oracle.
Directory separation does not itself enforce access. Blinding is partial by design and
requires reviewer limitation notes. Aggregation and cross-arm comparisons are outside
the per-run evaluator itself; the Phase 09.5-P3 layer below consumes its validated,
fresh results.

## Phase 09.5-P3 aggregation and reports

`benchmark/analytics.py` is a deterministic, local-only layer over evaluator bundles. It
validates each bundle and run result, recalculates each v1.2 result against source
records, and rejects stale results, duplicate run identities, replacement runs and
contradictory arm configurations. It also validates the output against
`schemas/analytics.v1.schema.json`. Raw reports, reviewer rationales, evidence text,
ground-truth criteria and restricted join maps are never copied into an analytics
artifact. De-identified defect identity analysis is opt-in.

Each input benchmark/configuration set becomes its own cohort. Multiple explicit inputs
can cover separately frozen application or model cohorts; they stay separate in the
output. A cohort key includes benchmark and protocol revisions, application/data/
environment/task revisions and all three arm configurations. Pairing uses the same
matched block and only completed runs with valid results and a measured value for the
metric in both arms. Invalid, incomplete and failed runs remain in distributions and
individual results but do not enter primary paired differences. Missing arms and
metric-specific unavailable/not-applicable values are counted rather than imputed.

The comparison directions are B−A (skills contribution), C−B (MCP engine contribution)
and C−A (complete BugAtlas configuration). Each metric includes the individual paired
differences, pair count, median and range, plus the independent arm-median difference as
a separate number. They are not interchangeable. Numeric zeros remain measured zero.
The evidence-quality mean is included as specified by the ordinal 0–2 reviewer rubric;
other distribution means are omitted. No universal score, relative-change estimate,
token estimate or price estimate is generated.

Defect summaries show per-run unique counts, the sum of those counts and cumulative
distinct identities separately. Optional identity analysis reports per-defect frequency,
cross-arm discovery and sample-exclusive discovery. `--include-defect-identities` opts
into these opaque identities and should be used only for approved de-identified data.
Reports do not expose restricted reproduction details, triggers, adjudication rationales
or reviewer-only fields.

### CLI

All operations use explicit paths and refuse to overwrite an existing output. `evaluate-bundle`
calls the existing `evaluate_run` service for each run, validates the assembled result
bundle and writes it once. It replaces the former per-run output plus manual JSON result
array assembly. For legacy
v1.0/v1.1 results, re-evaluate each run and replace the bundle's result array with the
new v1.2 result records before aggregation. Preserve the earlier bundle separately.

```sh
python -m benchmark.cli evaluate --input reviewed-bundle.json --run-id run-A-01 \
  --reviews reviewer-ledger.json --output /tmp/result-A-01.json
# Evaluate all run IDs in one operation. Keep the source bundle unchanged.
python -m benchmark.cli evaluate-bundle --input reviewed-bundle.json \
  --reviews reviewer-ledger.json --output evaluated-bundle.json
python -m benchmark.cli aggregate --input evaluated-bundle.json \
  --reviews reviewer-ledger.json --output /tmp/aggregate.json
python -m benchmark.cli compare --input evaluated-bundle.json \
  --reviews reviewer-ledger.json --output /tmp/comparisons.json
python -m benchmark.cli report --input /tmp/aggregate.json --format markdown \
  --output /tmp/summary.md
python -m benchmark.cli report --input /tmp/aggregate.json --format html \
  --output /tmp/report.html
python -m benchmark.cli export-summary --input /tmp/aggregate.json \
  --output /tmp/tables.csv
```

For separate cohorts, repeat `--input` on `aggregate`/`compare`. The JSON artifact is the
complete machine-readable report. CSV contains documented run-level and paired rows and
escapes spreadsheet formulas. Markdown is GitHub-ready. HTML is static and self-contained
with inline styling; it uses no scripts, remote assets, frameworks, telemetry or server.
Fictional fixture outputs carry an explicit `FICTIONAL DATA` label. Output content is
deterministic for identical inputs and options. The source and per-result SHA-256 digests,
cohort IDs, protocol/ground-truth/adjudication revisions, denominators, exclusions and
missing reasons are retained for reproducibility.

Generate the recorded per-block order before any execution with
`randomize-schedule --seed SEED --block ID ... --output schedule.json`. The versioned
`sha256-arm-ranking-v1` procedure implements the protocol's recorded-seed requirement;
run `validate-bundle` after copying each order and position into the run manifests.

Example fictional preview from the five-block synthetic regression: arm B detects the
same fictional novel identity in five runs, so the sum of per-run detections is 5 while
cumulative distinct discovery is 1. In a constructed execution-time example, B−A paired
differences are `[0, 0, -99, 0, 0]`, whose median is `0`; the independent arm median
difference is `1 - 100 = -99`. These values are test data only and are not actual agent
performance.

Analytics remain descriptive. Five blocks do not support a power claim or general
effectiveness conclusion. A result digest proves which represented records were used,
not that the oracle is correct, reviewers are independent, or evidence is authentic.
Only fictional fixtures are evaluated here; this work does not run agent trials or the
official benchmark.
