# Benchmark collection and evaluator

This standalone local tool set implements Phase 09.5-P2 preparation and per-run
evaluation. It consumes the versioned contracts and explicit human adjudications from
[`benchmark/`](../benchmark/). It does not launch agents, browsers, MCP clients or an
external model. Repository fixtures are fictional. This work does not start the pilot,
official benchmark or Phase 09.5-P3.

## Documents and contracts

- [Experimental method, isolation and reproducibility](protocol/METHODOLOGY.md)
- [Defect adjudication workflow](protocol/ADJUDICATION.md)
- [Metric definitions and aggregation](protocol/METRICS.md)
- [Data contracts and storage boundary](protocol/DATA_CONTRACTS.md)
- [v1.0 source contracts](schemas/contracts.v1.schema.json)
- [v1.1 result extension](schemas/contracts.v1.1.schema.json)
- [Independent reviewer ledger](schemas/reviewer-ledger.v1.schema.json)

The evaluator keeps collection validation, evidence export, independent reviewer
decisions, final adjudication validation, identity matching, metric calculation and
result validation as separate operations. It counts only explicit adjudicator-approved
known matches and confirmed novel identities. It does not decide whether a claim is a
defect.

The v1.1 result extension adds duplicate rate, investigation count/range, executed
variation signatures, relationship denominator state, token-source provenance, seven
input digests and calculation limitations. Older v1.0 records remain accepted. Results
are validated against the strict v1.1 schema; run manifests and earlier contracts retain
their v1.0 schemas.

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

## Evaluate and export one run

```sh
python -m benchmark.cli evaluate \
  --input reviewed-bundle.json --run-id run-C-01 --reviews reviewer-ledger.json \
  --output /tmp/result-C-01.json
python -m benchmark.cli export-result \
  --input evaluated-bundle.json --run-id run-C-01 --reviews reviewer-ledger.json \
  --output /tmp/result-C-01.json
```

The result is a strict `validated_run_result` v1.1 JSON object. Evaluation is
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
this per-run evaluator phase.
