# Benchmark operator runbook

This runbook prepares a controlled benchmark; it does not authorize or start one.
The checked-in records and decisions are fictional. Never use their synthetic
reviewer identities as evidence of human participation or their metrics as product
performance.

## Readiness gate

The current status is **NO-GO for formal execution** until every item below has a
named owner, approved evidence and a frozen record. Do not use an exploratory pilot
as a formal block.

- [ ] Complete the third exploratory pilot and record its separate configuration and
  findings. Keep its data out of formal arm comparisons.
- [ ] Complete the matching Playwright-only readiness control.
- [ ] Obtain approval for the target, named environment and authorized operations.
- [ ] Freeze eligible ground truth, oracle criteria and confirmation evidence before
  any formal run; record its digest and keep it evaluator-only.
- [ ] Confirm two independent reviewers, a third-review path and separate access
  arrangements for raw reports, reviewer exports, join map, ground truth and
  adjudications.
- [ ] Demonstrate reliable browser and BugAtlas call telemetry, including rejected,
  failed and retried calls, and preserve trace evidence.
- [ ] Freeze the final protocol, prompt, task, sample size, stopping rule and all
  application, model, tool and skill versions before execution.
- [ ] Confirm a fresh isolated agent session and verified reset of the application
  snapshot before every run. Preserve reset evidence; the current bundle contract
  does not independently prove that an external reset happened.
- [ ] Confirm the Skills Only host exposes Playwright MCP and the unchanged skills,
  with no BugAtlas MCP endpoint, credentials, proxy route or session store.

Directory names and Unix modes are not access-control enforcement. The operator is
responsible for assigning separate OS accounts, groups or approved storage ACLs;
limiting credentials; recording owners and access lists; and setting retention,
backup, encryption and recovery rules. Keep the restricted join map separate from
reviewer exports. Check report free text and evidence for arm clues: structured
blinding cannot prevent wording or tool traces from revealing the arm.

IMP-028 — Runtime Observability & Silent Failure Detection — is planned separately
after this phase. Freeze the final Agent Skills revision only after IMP-028 and a
subsequent readiness validation. This phase does not implement IMP-028.

## Pin and record the conditions

Before scheduling, pin the model name and version, reasoning effort and sampling
controls; agent host and client/version; application and initial-data revisions;
roles and permitted operations; browser and Playwright MCP versions; BugAtlas MCP and
catalog taxonomy/content versions when used; Agent Skills revision; and task, prompt and
reporting revisions.
The three configurations must share all conditions except the declared capability
differences:

- A: Playwright MCP only.
- B: Playwright MCP and unchanged BugAtlas Agent Skills, without BugAtlas MCP.
- C: Playwright MCP, the same Agent Skills as B, and BugAtlas MCP.

Confirm the CLI contract check rejects arm capability mismatches. The operator must
still verify the actual host inventory and network boundary, which static JSON cannot
prove.

Discover network request and console tools from the live Playwright MCP schemas. Where
supported, provide the same capabilities in every arm, record unavailable capabilities,
and count technical inspections in the browser-call ceiling just like other browser tools.

### Independent browser invocation counter

Before any Pilot 05 or formal browser execution, complete the
[standalone STDIO proxy calibration and Windows setup](browser_accounting/README.md).
Place the proxy between the host and the same pinned Playwright MCP server in every arm.
Keep its accounting JSONL outside the evaluated agent workspace, under the operator's
existing isolation boundary. Verify that the evaluated agent cannot read the log; if
the current project isolation does not provide that boundary, do not begin browser
execution and record the blocker. Do not modify global Codex configuration or require
permission/security-policy changes.

Reconcile every run's independent log and attach only the sanitized reconciliation
summary to the operator record. The denominator is usable only when reconciliation is
`valid` and complete. Keep BugAtlas MCP counts separate. Count every `tools/call` request
observed at the proxy once, including rejected, failed, retried and timed-out requests.
Tool discovery, initialization, internal browser operations, and host-side rejections
before the proxy are outside that count. Preserve the existing 120-call ceiling and all
protocol thresholds and adjudication rules. Do not enable a proxy-enforced budget; stop
using the existing matched operator procedure.

## Produce and freeze the run order

Use unique block IDs and a recorded seed before viewing outcomes. The schedule uses
`sha256-arm-ranking-v1`: for each block, it sorts A/B/C by the SHA-256 digest of the
algorithm name, seed, block ID and arm. This implements the protocol's independent,
reproducible per-block pseudorandom order and is stable across Python versions. Keep
the schedule artifact and do not regenerate it after execution begins.

Portable shell:

```sh
python -m benchmark.cli randomize-schedule \
  --seed study-seed-2027-01 \
  --block block-01 --block block-02 --block block-03 --block block-04 --block block-05 \
  --output /secure/operator/schedule.json
```

Windows PowerShell:

```powershell
python -m benchmark.cli randomize-schedule `
  --seed study-seed-2027-01 `
  --block block-01 --block block-02 --block block-03 --block block-04 --block block-05 `
  --output 'D:\Benchmark\restricted\schedule.json'
```

Copy each block order and each run's position into the run manifests, then validate
the full bundle. The command validates the schedule schema; `validate-bundle` checks
that run positions agree with the stored order.

## Execute and collect

Manually prepare one fresh agent session for every scheduled arm run. Reset and verify
the same disposable application snapshot before each session. Do not reveal other
runs' reports, findings, ground truth, adjudications or reviewer notes. Stop at 120
browser calls, counting rejected, failed, retried and timed-out calls. Keep BugAtlas
MCP calls separate. Do not target external or irreversible actions.

At the end of each arm run, stop the browser session, retain the append-only accounting
artifact under operator access, and run
`python -m benchmark.browser_accounting.reconcile <accounting-log>`. Any malformed,
duplicate, unresolved, or persistence-failed event makes the count incomplete/invalid;
retain it and follow the protocol's invalid-run adjudication requirements rather than
replacing or correcting it silently.

Preserve original reports and sanitized traces as received. Record timestamps with
UTC offsets, all required revisions, actual tool-call telemetry, failed or incomplete
status, deviations and evidence handles. If a comparability-breaking setup or reset
failure compromises a block, retain its original runs, mark the affected run(s)
invalid with reason and evidence, and use new run IDs for a complete replacement
block. Do not replace a poor result or an early stop. Keep usable partial results
incomplete; a setup failure with no agent execution is failed. An over-budget run
retains the measured call count and `browser_call_limit_exceeded` code.

```sh
python -m benchmark.cli validate-bundle --input reviewed-bundle.json
python -m benchmark.cli collect --input reviewed-bundle.json --store /secure/operator/collection
python -m benchmark.cli verify-store --store /secure/operator/collection
```

```powershell
python -m benchmark.cli validate-bundle --input 'D:\Benchmark\reviewed-bundle.json'
python -m benchmark.cli collect --input 'D:\Benchmark\reviewed-bundle.json' --store 'D:\Benchmark\restricted\collection'
python -m benchmark.cli verify-store --store 'D:\Benchmark\restricted\collection'
```

`collect` takes explicit input only. It does not discover ground truth. It copies
reports unchanged and hashes imported files. `verify-store` detects altered or
missing inventoried files; it cannot verify that an external evidence handle is
authentic or that the frozen oracle is correct.

## Independent review and adjudication

Prepare reviewer packets only after collection. Keep the join map with the custodian
under its own restricted access. Reviewers receive opaque IDs and the minimum
sanitized report, findings, evidence and investigation context. They return their
own initial decisions, evidence references, rationale, blinding status and a
limitation note. Do not generate, infer or automate human decisions. Distinct IDs in
the validator cannot prove reviewer independence; access arrangements and work
records must establish it.

```sh
python -m benchmark.cli prepare-review --input reviewed-bundle.json \
  --output /secure/reviewer/review-packet.json \
  --join-map /secure/custodian/restricted-join-map.json
python -m benchmark.cli map-reviews --reviews /secure/reviewer/returned-ledger.json \
  --join-map /secure/custodian/restricted-join-map.json \
  --output /secure/custodian/mapped-ledger.json
python -m benchmark.cli validate-adjudications --input reviewed-bundle.json \
  --reviews /secure/custodian/mapped-ledger.json
```

```powershell
python -m benchmark.cli prepare-review --input 'D:\Benchmark\reviewed-bundle.json' `
  --output 'D:\Benchmark\reviewer\review-packet.json' `
  --join-map 'D:\Benchmark\custodian\restricted-join-map.json'
python -m benchmark.cli map-reviews --reviews 'D:\Benchmark\reviewer\returned-ledger.json' `
  --join-map 'D:\Benchmark\custodian\restricted-join-map.json' `
  --output 'D:\Benchmark\custodian\mapped-ledger.json'
python -m benchmark.cli validate-adjudications --input 'D:\Benchmark\reviewed-bundle.json' `
  --reviews 'D:\Benchmark\custodian\mapped-ledger.json'
```

Keep both initial decisions. Resolve disagreement through an independent third
reviewer or preserve the finding as inconclusive. Validate known matches against the
frozen eligible set, deduplicate underlying known and novel identities within each
run, and link duplicates only to a valid primary finding. Corrections append to
adjudication history; preserve prior decisions and results and evaluate a new copy
with a new output path.

## Evaluate, aggregate and report

The batch command calls the same per-run evaluator for every run, validates the full
result bundle and writes it once. It avoids 15 separate evaluation commands and
manual editing of the result array.

```sh
python -m benchmark.cli evaluate-bundle --input reviewed-bundle.json \
  --reviews /secure/custodian/mapped-ledger.json --output evaluated-bundle.json
python -m benchmark.cli aggregate --input evaluated-bundle.json \
  --reviews /secure/custodian/mapped-ledger.json --output aggregate.json
python -m benchmark.cli compare --input evaluated-bundle.json \
  --reviews /secure/custodian/mapped-ledger.json --output comparisons.json
python -m benchmark.cli report --input aggregate.json --format markdown --output report.md
python -m benchmark.cli report --input aggregate.json --format html --output report.html
python -m benchmark.cli export-summary --input aggregate.json --output report.csv
```

```powershell
python -m benchmark.cli evaluate-bundle --input 'D:\Benchmark\reviewed-bundle.json' `
  --reviews 'D:\Benchmark\custodian\mapped-ledger.json' `
  --output 'D:\Benchmark\results\evaluated-bundle.json'
python -m benchmark.cli aggregate --input 'D:\Benchmark\results\evaluated-bundle.json' `
  --reviews 'D:\Benchmark\custodian\mapped-ledger.json' `
  --output 'D:\Benchmark\results\aggregate.json'
python -m benchmark.cli compare --input 'D:\Benchmark\results\evaluated-bundle.json' `
  --reviews 'D:\Benchmark\custodian\mapped-ledger.json' `
  --output 'D:\Benchmark\results\comparisons.json'
python -m benchmark.cli report --input 'D:\Benchmark\results\aggregate.json' `
  --format markdown --output 'D:\Benchmark\results\report.md'
python -m benchmark.cli report --input 'D:\Benchmark\results\aggregate.json' `
  --format html --output 'D:\Benchmark\results\report.html'
python -m benchmark.cli export-summary --input 'D:\Benchmark\results\aggregate.json' `
  --output 'D:\Benchmark\results\report.csv'
```

JSON is `aggregate.json`. Preserve it with all three portable exports. Re-run
aggregation to a separate path and compare bytes or SHA-256 digests. Check each
source and result digest, status and metric-specific denominator. Confirm incomplete,
failed and invalid runs remain visible, missing values remain missing, and paired
differences use the same eligible matched blocks. Review HTML for self-containment
and escaped content, and review CSV with spreadsheet-safe formula handling. Outputs
refuse existing paths; use a new versioned path for corrections.

## Operator-command count

For one five-block, 15-run cohort, from bundle validation through reproducibility
check, the prior workflow required 28 commands: validation, schedule generation,
collection, store verification, review export, review mapping, adjudication
validation, 15 per-run evaluations, aggregation, three format exports and a second
aggregation. It also required one manual result-array edit. The batch evaluator
reduces this to 14 commands and zero manual transformations. This count excludes
manual agent sessions, application resets and reviewer activity, which cannot be
automated by this CLI.
