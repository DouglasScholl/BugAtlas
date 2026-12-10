# Pilot 05 readiness gate

**As of:** 2026-12-10
**Base:** `24df8dd52e86e741c0887e58d303510f3d04176b`
**Pilot status:** not started

## Outcome meanings

- **PASS** — the required behavior was directly observed at the specified boundary.
- **FAIL** — an observed required behavior failed, or a mandatory formal-benchmark gate is not met.
- **PENDING** — evidence is unavailable or the required real-client/operator check has not run.
- **NOT APPLICABLE** — the criterion is outside that readiness decision; explain why.

## Individual gates

| Criterion | Evidence boundary | Engineering pilot | Formal benchmark | Reason / next evidence |
| --- | --- | --- | --- | --- |
| Integrated local validation suite | CPython 3.12.14 on PR #44 merge snapshot | PASS | PASS | 431 tests, 89% coverage; static, Skill, catalog, rule, fixture and template validators passed. |
| Installed package compatibility | Wheel/sdist outside checkout plus installed-wheel official SDK STDIO journey | PASS | PASS | Both archives passed install/smoke; 7 installed-wheel SDK/STDIO regressions passed. Windows operator repeats the client-facing procedure. |
| Four-tool public contract | Official SDK `tools/list` and JSON Schema | PASS | PASS | High-level tools: `start_exploration`, `explore_next`, `record_outcomes`, `finish_exploration`; full server inventory remains larger. |
| Actual Codex tool exposure | Real model-facing Codex tool descriptions and fields | PENDING | FAIL | CLI app-server initialization stopped at read-only home. Confirm visible inventory, nested request fields, schema translation and Skill discovery on operator Windows. |
| Autonomous session start | Fresh request independently authored and sent by evaluated agent | PENDING | FAIL | No MCP calls reached the server. Run the supplied evaluator prompt unchanged; record attempts, rejects, diagnostics, assistance and persisted session. |
| Authorized exploration workflow | Actual agent uses only explicit scope and exclusions | PENDING | FAIL | SDK contracts pass; actual agent and target operations were not exercised. |
| Authorized condition discovery | SDK negative/positive contract plus real-agent interpretation | PASS (scripted contract) / PENDING (agent) | PENDING | Real agent must remain inside target/component/operation allowlist and honor exclusions. |
| Spontaneous investigation capability | Natural agent behavior on a blind fictional target | PENDING | PENDING | Scripted capability regression passes; no spontaneous agent behavior was observed. A directed test must be labeled directed. |
| Diagnostic-driven recovery | Safe rejection followed by agent correction | PASS (scripted contract) / PENDING (agent) | PENDING | SDK diagnostics and no-write regressions pass; no real-agent recovery occurred. |
| Resume and persistence | Separate process resumes saved session and verifies revision/state | PASS (scripted contract) / PENDING (client) | PENDING | Official STDIO restart/resume fixtures pass; no Codex-client persisted session exists. |
| Finalization and telemetry | Session finish and independent local event DB reconciliation | PASS (scripted contract) / PENDING (client) | PENDING | 10 physical calls matched 10 events; errors preserve unavailable response bytes; snapshot semantics retained. |
| Standard response profile | Default response behavior | PASS (scripted contract) | PASS | `standard` remains the default in `explore_next`. |
| Compact response profile | Opt-in brief and stable-ID detail at one revision | PASS (scripted contract) / PENDING (client) | PENDING | Revision consistency and detail availability pass SDK regressions; actual client interpretation is unobserved. |
| Independent browser call accounting | Official SDK fictional STDIO fixture plus four independently issued physical `tools/call` requests | PASS (synthetic fixture) | FAIL | Four requests reconciled exactly once: 2 successes, 1 tool rejection and 1 explicitly mapped controlled timeout. Real Playwright route and Codex Desktop loading remain pending; see [ADR 0033](decisions/0033-independent-browser-mcp-accounting.md) and [calibration evidence](evidence/browser-accounting-synthetic-calibration.json). |
| Actual Playwright proxy compatibility | Windows operator connects the project-local proxy to the pinned real Playwright MCP server using disposable synthetic data | PENDING | FAIL | Cloud validation used only the fictional SDK server. Complete the direct Windows smoke and reconcile its private accounting artifact before browser pilot use. |
| Independent review | Separate reviewer follows repository and benchmark review requirements | PENDING | FAIL | PR #44 review history and this phase's independent review are not asserted here. Obtain independent review of implementation and protocol evidence. |
| Benchmark prerequisites | Frozen protocol, matched controls, task/target revisions, equal browser setup and approved budget | PENDING | FAIL | Follow existing `benchmark/OPERATOR_RUNBOOK.md` and protocol unchanged. Do not tune thresholds. |
| Ground-truth adjudication | Evaluator-only frozen truth and independent blinded adjudicators | NOT APPLICABLE to exploratory pilot | FAIL until complete | Formal comparisons require external frozen ground truth, independent review/adjudication and dispute handling; never package truth in agent materials. |

## Readiness decisions

### Exploratory Pilot 05

**PENDING / do not start yet.** Local engineering contracts and installed packaging pass.
Before a bounded exploratory pilot, the operator must complete the actual-client runbook,
verify that the agent sees meaningful schemas and Skills, observe one independent
autonomous start, and validate the authorized workflow on an approved fictional or
disposable target. Any assistance must be disclosed. The browser call budget must have an
independent host-side counter before browser activity is authorized for the pilot.

### Formal comparative benchmark

**FAIL / NO-GO.** The required client behavior, independent browser measurement, control
run, external ground-truth freeze, independent adjudication and independent review gates
are not resolved. Continue to apply the existing benchmark protocol and thresholds.
Passing local or installed SDK scripts does not satisfy these gates.

## Blocker register

| ID | Blocker | Owner / next action | Closure evidence |
| --- | --- | --- | --- |
| B-042-01 | Current checkout's `.git` metadata is read-only; no local task branch exists. The remote feature branch and PR were created through the GitHub API. | Independent reviewer reviews [PR #45](https://github.com/DouglasScholl/BugAtlas/pull/45); synchronize to a writable checkout if follow-up changes are needed. | Conventional remote commits based on confirmed PR #44 SHA; review findings resolved and local checkout synchronized. |
| B-042-02 | Codex CLI app-server cannot initialize under the current read-only Codex home. | Windows operator follows [Codex runbook](CODEX_CLIENT_VALIDATION_RUNBOOK.md); keep global config unchanged unless explicitly approved. | CLI version, four tool names and fields observed in the model-facing client; schema and Skill checks recorded. |
| B-042-03 | Autonomous start and workflow were not executed in the real client. | Run evaluator prompt unchanged, then run the blinded fictional workflow. | Raw event metadata and state checks with autonomous/assisted labels and operator interventions. |
| B-042-04 | Synthetic independent counter calibration is complete; actual Playwright MCP and Codex Desktop route are not verified. | Windows operator performs direct disposable-data smoke using the [proxy guide](../benchmark/browser_accounting/README.md); keep Pilot 05 blocked meanwhile. | Directly verified Playwright MCP initialization/tools/list/calls, valid reconciliation and process cleanup. |
| B-042-05 | Independent review and formal benchmark control/adjudication prerequisites remain open. | Request independent reviewers under existing governance; prepare controls and frozen evaluator-only materials separately. | Review decisions, control-run evidence, frozen truth digest and validated adjudications under the existing protocol. |
