# Phase 09.4.10.9 — Integrated validation and Pilot 05 readiness

**Task:** TASK-042 / IMP-042
**Reviewed base:** `72af46b8c95f20356a18b8a0d68234e0156d626a` (confirmed PR #44 merge)
**Execution date:** 2026-12-09 (America/Sao_Paulo)
**Validation status:** local scripted contracts PASS; actual Codex-client checks PENDING

## Scope and method

The local checks ran from an exported snapshot of `origin/main` at the reviewed base, then
from the matching workspace tree. No Almost Works assets, historical pilot databases,
seeded defects, solutions, real corporate data or benchmark ground truth were accessed.
All new test data is fictional. MCP journeys use the official Python MCP SDK, real child
process STDIO, and temporary SQLite stores. The installed-distribution journey launches
the wheel's `bugatlas` executable from an isolated virtual environment; the Python SDK
test driver runs separately from the checkout. It does not call the Python package under
test by importing it from the checkout.

The real Codex CLI executable was present (`codex-cli 0.172.0-alpha.2`) and reported an
existing ChatGPT login. One isolated `codex exec --json --ephemeral` launch attempt failed
before initialization with `failed to initialize in-process app-server client: Read-only
file system (os error 30)`. No BugAtlas MCP call reached the server: zero tool attempts,
zero rejections, zero diagnostics, zero operator interventions, and no assisted request.
The client schema, tool presentation, and autonomous behavior therefore remain
unobserved. The read-only Codex home was not copied or changed. Chromium and Playwright
Python were installed, but this run had no browser MCP server or host-side browser call
counter; no browser interaction was attempted through Codex. Separately, a headless
Chromium/Playwright smoke of the new local fictional fixture passed and reproduced its
filter inconsistency through six explicit Playwright page actions (navigation, filter,
form fill, status selection, submit and filter reset). That is direct scripted browser
QA, not a Codex browser-tool count or counter validation.

## Integrated local validation

| Check | Observed result |
| --- | --- |
| Base | `origin/main` resolves to the exact confirmed PR #44 merge SHA above; IMP-035–041 and the integrated fixes are present. |
| Locked environment | `uv sync --locked` passed on Linux, CPython 3.12.14, MCP SDK 1.30.0, SQLite 3.53.1. |
| Full local suite | `431 passed in 315.17 s`, 89% coverage (6,299 statements). |
| Static checks | Ruff check passed; format check passed (273 files); Mypy passed (36 source files). |
| Skills and knowledge | Six Skills validated; 52 scenarios / 11 dimensions validated; 32 rules and 102 patterns / 26 heuristics validated. |
| Offline evaluation and templates | Hypothesis smoke executed 7 of 44 fictional cases; template validation passed. Authored proxy labels are not independent review. |
| Distribution | Wheel `419,291 B`; sdist `272,657 B`. Archive validation and outside-checkout installs passed. Each installed artifact completed catalog, doctor, skills, index, sessions, MCP handshake, `uv tool install`, and `uvx` smoke. |
| Installed integration journey | `scripts/validate-installed-integration.py`: installed wheel version `0.1.0.dev0`; 7 selected SDK/STDIO workflow regressions passed in 21.82 s. |

The installed integration runner covers flat start/resume schema rules; the complete
workflow with planner-generated work, candidate detail, rejection/recovery, replay,
restart and finish; explicitly authorized condition discovery; explicit resume;
spontaneous registration; standard/compact recommendation and detail behavior; and
IMP-040 event reconciliation. Its constituent synthetic journeys use isolated temporary
session, index and telemetry databases. It is a scripted contract fixture, not an
autonomous agent run.

Reproduce on a supported developer checkout:

```sh
uv sync --locked
uv build --wheel --clear --out-dir dist
uv run python scripts/validate-installed-integration.py
```

The runner requires exactly one wheel in `dist/`; it creates a temporary venv, installs
the wheel, verifies its installed metadata version, launches its CLI over STDIO, then
removes the temporary installation and SQLite files. The standard full check remains
`uv run pytest` plus the commands in [Testing](TESTING.md).

## IMP-035–041 traceability

| Improvement | Pilot 04 problem | Implemented correction | Relevant regression evidence and observed result | Remaining uncertainty | Actual client requirement |
| --- | --- | --- | --- | --- | --- |
| IMP-035 | Complex conditional start schema; historical rejected request bodies are absent and Codex once displayed `request` as unknown. | Flat typed `request` schema; mode rules and safe diagnostics stay authoritative at runtime. | `test_start_schema_is_flat_and_runtime_preserves_start_resume_rules`; official SDK validates schema, incomplete start is rejected before persistence, valid start/resume works. Installed-wheel run passed. | Historical payload shape is unknowable; SDK JSON Schema validity does not prove Codex's translation. | Inspect the four high-level tools and visible nested `request` fields in the pinned Codex client; independently submit start. |
| IMP-036 | A condition found in context was not in the explicit condition allowlist. | Default-off per-target `discover_conditions`, bounded by already authorized target/components/operations; exclusions prevail. | `test_authorized_condition_discovery_over_real_stdio`; authorized discovery and scope rejection pass over official SDK STDIO. | No claim that an agent distinguishes condition discovery permission from general target authorization. | Agent must preserve explicit exclusions and call only within the authorized target and operations. |
| IMP-037 | An observation could not become an eligible outcome without a planner candidate. | Optional, evidence-backed spontaneous registration for a persisted, authorized surface. | `test_spontaneous_discovery_registers_and_validates_without_planner_candidate`; registration, evidence checks, outcome and persistence pass synthetically. | Spontaneous agent discovery is unexercised; scripted directed registration is not spontaneous behavior. | Observe natural discovery separately; if directed, label it a capability test. |
| IMP-038 | Workflow, optional observation, request/revision, candidate registration and detail semantics were easy to misuse. | Clarified four-tool flow, stale revision checks, idempotency, candidate registration/detail and recovery receipts. | `test_complete_workflow_survives_restart_and_batch_retry`; restart, replay, recovery, candidate detail, outcome and finish paths pass. | Test scripts follow known calls and cannot establish independent construction or operator usability. | Agent independently chooses tools, handles a recoverable rejection, resumes, and finishes. |
| IMP-039 | Sanitization and domain failures could provide generic diagnostics or risk echoing rejected input. | Structured safe diagnostics identify field/category/constraint and correction without returning rejected text. | `tests/integration/test_mcp_diagnostics_stdio.py` plus recovery regressions; included in the 431-test pass. | Agent interpretation of diagnostics was not observed in the real client. | Trigger a safe synthetic rejection, collect its diagnostic, and observe the agent correct it without help. |
| IMP-040 | Finish omitted telemetry summary; rejected result bytes are outside the dispatch boundary. | Shared pre-current-call snapshot summary; retain null response sizes with a fixed unavailable reason. | `test_imp040_synthetic_journey_reconciles_inflight_and_final_events`; independent harness count reconciles 10 calls to 10 rows. | SDK-created error envelope bytes remain unavailable; no host/browser/provider accounting. | Compare Codex-visible summaries with the persisted session snapshot; do not infer unavailable bytes. |
| IMP-041 | Planner responses repeated detail; standard profile needed to remain compatible. | `standard` stays default; opt-in `compact` shortlist declares omissions and supports stable-ID full detail from a revision-consistent snapshot. | `test_explore_next_recommend_detail_register_journey_over_stdio`, stale snapshot regression and installed wheel run pass. Paired scripted journey: 24 calls unchanged; combined payload 88,285→87,831 B (−454, −0.51%); compact shortlist 6,427→5,910 B (−8.04%); schemas 33,649→33,944 B. | JSON byte changes are not tokens, provider cost or actual context; no client rendering or agent choice observed. | Confirm default standard profile; separately test compact revision consistency, omitted-fields understanding and detail availability. |

## Scripted SDK measurement reconciliation

The IMP-040 synthetic STDIO journey supplies the independently counted local baseline.
Its harness counter observed 10 physical BugAtlas MCP dispatches and the telemetry DB
contained 10 corresponding events: 7 accepted, 3 rejected, 8 session-attributed, and 2
unattributed. It measured 3,709 request bytes and 38,558 structured result bytes across
7 successful responses. Three error response sizes remained unavailable with reason
`sdk_error_envelope_outside_dispatch_boundary`. The harness observed one recovery replay,
zero low-level fallbacks, and no operator intervention. The finish response snapshot
contained 6 prior persisted events; a subsequent checkpoint contained 7; the final DB
contained 8 events attributed to that session. These are separate snapshot points, not
missing calls.

The IMP-041 paired response journey independently counted 24 physical calls in both
profiles, with 17 accepted, 7 intentional rejections, 3 recovery attempts, 1 detail
retrieval, and no low-level fallback. Standard request/result totals were 10,005 / 78,280
B; compact totals were 10,063 / 77,768 B. The combined difference is −454 B. Browser
calls were not involved in either measurement. JSON bytes are not model tokens or
provider costs.

No actual-client measurement exists for this phase: 0 BugAtlas calls, 0 events, 0
session-attributed events, 0 browser calls, 0 recovery attempts, 0 operator interventions,
0 low-level fallbacks, and 0 measured request/result bytes. The tool launch failed before
MCP initialization; those zeros describe an unexecuted measurement, not measured zero
work.

## Client constraints, defect handling, and limits

The earlier report `request: unknown` remains unresolved as a Codex model-facing schema
translation question. IMP-035 removed the most complex conditional JSON Schema forms,
and the SDK validates the nested schema, but this run did not reach model tool discovery.
The Codex CLI itself runs, but its in-process app-server could not initialize in the
read-only home. Do not copy credentials or relax the filesystem policy to force this
check. The Windows procedure in [the Codex runbook](CODEX_CLIENT_VALIDATION_RUNBOOK.md)
uses an isolated validation workspace and temporary data stores.

No reproducible product defect was found. An early validator invocation on an exported
source archive lacked Git metadata; repeating it in a temporary Git-backed snapshot
passed. The first runner draft assumed `bugatlas --version`; the CLI has no such option,
so the final harness verifies `importlib.metadata.version` from its isolated install.
Neither was a BugAtlas runtime defect and neither result was counted as a product failure.

The independent ParcelDesk fixture in `evaluation/imp-042/target/` is fictional,
network-free and resettable by page reload. The evaluator-only expected behavior and
planted inconsistency are in `evaluation/imp-042/EVALUATOR_ONLY.md`; the two prompt files
contain no expected outcome or defect location. The direct Playwright smoke validates
that this synthetic UI is usable and that the evaluator condition exists. It is not an
agent finding and contributes no Pilot 05 effectiveness result.

Do not claim the actual Codex four-tool inventory, nested schema presentation, Skill
discovery, autonomous start, diagnostic recovery, spontaneous behavior, browser
availability, independent browser-call count, or Codex-side session persistence from the
SDK evidence. No hosted CI, independent human review, Pilot 05, or formal benchmark is
claimed.

## Decision

Engineering readiness for a bounded exploratory Pilot 05 is **PENDING** until a pinned
real-client run independently discovers and starts the session, completes authorized
workflow recovery, and browser calls can be counted independently. Formal comparative
benchmark readiness is **FAIL / NO-GO** at this gate: actual client behavior, independent
browser instrumentation, frozen external ground truth and oracle criteria, independent
review/adjudication, and control-run prerequisites are not all satisfied. Existing
benchmark thresholds and adjudication rules remain unchanged. Pilot 05 was not started.

See the [individual readiness checklist and blocker register](PILOT_05_READINESS.md) and
the [Windows Codex runbook and evaluator prompt](CODEX_CLIENT_VALIDATION_RUNBOOK.md).
