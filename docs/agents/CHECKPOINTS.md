Warning: truncated output (original token count: 28960)
Total output lines: 573

# Checkpoints

## TASK-027 — MCP contract regression baseline

- Base — `origin/main` `658cb20f2dc91f558ab9585a2320aa9335f23722`, including PR #29; audited runtime `55663980ef73ed18c4138770c354536d9747b00d`.
- Revisions recorded — Agent Skills `059c021` / combined head `2ad7276`; catalog taxonomy/content `1.0.0`, RECOV-009/010 and HEUR-026 content `1.0.0`; official SDK `mcp==1.30.0`.
- Work — official real-STDIO fixtures and report created; no production code/schema/Skill/catalog/pilot changes. The report marks current behavior, pending acceptance, security/compatibility effects and unresolved audit-only evidence.
- Validation — full suite 371 passed in 280.15 s on Linux CPython 3.12.14 at 88% package coverage; 13 focused STDIO/workflow tests passed. Ruff check/format, strict Mypy (`src benchmark`), template, 637-path collision scan, six-Skill and catalog (102 patterns/26 heuristics) validators passed. Hosted checks and independent review remain pending.
- Scripted journey metrics — 24 BugAtlas MCP calls, 7 rejected, 3 recovery calls, 9,946 request bytes, 66,194 response bytes, 5,657-byte shortlist, 3,308-byte detail, 3 candidates and 12 agent-reported investigation interactions. Browser calls were 0 because none were run; scripted metrics do not establish agent performance.
- Recovery commit — `913158bac6632f168e5cfcadddb90f78ef4f5072` (`test(mcp): add contract regression baseline`).
- Hosted checks — all eight passed on PR #30 head `ff15fa86db131fa3ab08eba08360aecff28b99ee`: Python 3.12/3.13/3.14, Linux/macOS/Windows package installs, and template/evidence checks. No independent review is recorded; do not merge.
- Next — review and commit the diff, push and open the private PR. Do not proceed to Phase 09.4.8.2.

## TASK-024 — Benchmark integration and validation

- Date — 2026-12-07.
- Base — verified fetched `origin/main` at merged PR #26 `9688d6ad2c64fa3563a9f829b98b1825621110ff`; branch `test/benchmark-integration-validation`.
- Scope — fictional end-to-end integration, method and isolation audit, operator workflow; no live agent, real ground truth, runtime/Skills/MCP change, IMP-028 or UI work.
- Changes — schedule CLI (`sha256-arm-ranking-v1`); arm configuration schema v1.3 pins agent client/version; capability boundary validator; batch evaluator using `evaluate_run`; atomic file output and staged collection; 15-run full CLI lifecycle; PowerShell/shell runbook; validation report; ADR 0022.
- Synthetic expectations — A/B/C each have five runs across five blocks. A: four valid and one invalid; B: four valid and one incomplete; C: four valid and one failed. B's five detections resolve to one fictional novel identity. B−A execution time has four eligible pairs `[0, 0, -99, 0]`, paired median 0 and independent median difference −99. No actual reviewer participated.
- Validation — benchmark-focused suite: 59 passed in 159.73s, 83% total coverage across `benchmark/` (1,496 statements); `schedule.py` 100%, analytics 87%, evaluator 88%, CLI 78%, validator 77%. Full suite: 361 passed in 259.29s at 88% installed-runtime package coverage (5,171 statements). Ruff check and format, strict Mypy (`src benchmark`), fictional bundle/adjudication validators, Skills/rules/catalog/hypothesis/retrieval/MCP/session smoke checks, template validation, package build/distribution validation, outside-checkout wheel/sdist smoke, resource sync, and 622-path collision scan passed. `actionlint` is unavailable locally. Full local commands and outputs are recorded in the PR/check log.
- Review finding — automated review found a legacy arm configuration compatibility error from indexing new client metadata before applying defaults. The fields were removed from direct indexing; a v1.0 arm configuration regression now passes with `not_recorded` output.
- Hosted checks — on code head `b596276`, Python 3.12/3.13/3.14 passed [Python quality](https://github.com/DouglasScholl/BugAtlas/actions/runs/47894279266), Linux/Windows/macOS passed [Python distributions](https://github.com/DouglasScholl/BugAtlas/actions/runs/47894279280), and the latest template/evidence run passed [template validation](https://github.com/DouglasScholl/BugAtlas/actions/runs/47894379923). The review fix is on that checked head. No independent human review is recorded.
- Limitations — reset success, tool/network isolation, independent human reviewers, external ACLs, oracle quality, and evidence authenticity are outside what these JSON records can prove.
- Readiness — no-go: third pilot, matching Playwright-only readiness control, approved target/frozen truth, independent reviewers/access arrangements, reliable telemetry, final protocol. IMP-028 follows separately; final Skill freeze waits for it and subsequent readiness validation.
- Delivery — five Conventional Commits are on private [PR #27](https://github.com/DouglasScholl/BugAtlas/pull/27); the automated review thread is resolved. Keep the PR unmerged pending independent human review.

Use the [checkpoint template](../../templates/CHECKPOINT.md) after planning, functional stages, architecture changes, blockers and before transfer.

| Task | Latest checkpoint | Git reference | Date |
| --- | --- | --- | --- |
| TASK-001 | [Post-merge verification](#task-001--post-merge-verification) | `d72f632331b2c9783149d02bd0fa0760b2957a38` | 2026-11-30 |
| TASK-002 | [Integration and remediation](#task-002--integration-and-remediation) | `fix/knowledge-foundation-remediation` | 2026-11-30 |
| TASK-003 | [Retrieval verification](#task-003--retrieval-verification) | `feat/contextual-retrieval-engine` | 2026-11-30 |
| TASK-004 | [MCP verification](#task-004--mcp-verification) | `feat/mcp-server` | 2026-12-01 |
| TASK-005 | [Skill validation](#task-005--skill-validation) | `feat/agent-skills` | 2026-12-01 |
| TASK-006 | [Heuristic engine verification](#task-006--heuristic-engine-verification) | `feat/heuristic-engine` | 2026-12-01 |
| TASK-007 | [Session verification](#task-007--session-verification) | `feat/session-coverage-management` | 2026-12-01 |
| TASK-025 | [Runtime observability and silent failure detection](#task-025--runtime-observability-and-silent-failure-detection) | `feat/runtime-observability` | 2026-12-07 |
| TASK-026 | [MCP contract audit](#task-026--mcp-contract-audit-checkpoint) | `docs/mcp-contract-audit` | 2026-12-08 |
| TASK-009 | [Phase 09.2 local validation](#task-009--phase-092-local-validation-2026-12-04) | `docs/github-presentation-and-branding` | 2026-12-04 |
| TASK-011 | [Pilot session and MCP reliability](#task-011--pilot-hardening-verification) | `fix/pilot-session-and-mcp-reliability` | 2026-12-05 |
| TASK-012 | [Exploratory intelligence refinement](#task-012--phase-0943-verification) | `645c41fff0f68fc2ec9fd807b8d9a48a74df8ad1` | 2026-12-05 |
| TASK-013 | [Installation, usability and Windows CI](#task-013--phase-0944-initial-checkpoint) | `fix/windows-ci-installation-and-usability` | 2026-12-05 |
| TASK-014 | [Windows path-collision hotfix](#task-014--windows-path-collision-hotfix) | `fix/windows-path-collision` | 2026-12-06 |
| TASK-010 | [Packaging and installation experience](#task-010--packaging-and-installation-experience) | `feat/distribution-and-installation` | 2026-12-04 |
| TASK-015 | [Observation and relationship engine](#task-015--observation-and-relationship-engine) | `feat/observation-relationship-engine` | 2026-12-07 |
| TASK-016 | [Invariant and hypothesis engine](#task-016--invariant-and-hypothesis-engine) | `feat/invariant-hypothesis-engine` | 2026-12-07 |
| TASK-017 | [Simplified MCP exploration workflow](#task-017--simplified-mcp-exploration-workflow) | `feat/simplified-mcp-exploration-workflow` | 2026-12-07 |
| TASK-019 | [Agent Skills Refactoring](#task-019--agent-skills-refactoring) | `refactor/observation-driven-agent-skills` | 2026-12-07 |
| TASK-023 | [Analytics and reporting](#task-023--analytics-and-reporting) | `feat/benchmark-analytics-reporting` | 2026-12-07 |
| TASK-032 | [Telemetry and accounting](#task-032--telemetry-and-accounting-implementation-checkpoint) | `feat/exploration-telemetry` | 2026-12-08 |
| TASK-038 | [Spontaneous investigation registration](#task-038--spontaneous-investigation-registration-checkpoint) | `feat/imp-037-spontaneous-registration` | 2026-12-09 |
| TASK-033 | [Post-pilot integrated validation](#task-033--post-pilot-integrated-validation-checkpoint) | `test/post-pilot-integration-validation` | 2026-12-08 |
| TASK-035 | [MCP client-compatible contracts](#task-035--mcp-client-compatible-contracts-checkpoint) | `feat/imp-035-mcp-client-contracts` | 2026-12-09 |
| TASK-039 | [Actionable and safe MCP diagnostics](#task-039--actionable-and-safe-mcp-diagnostics-checkpoint) | `feat/imp-039-actionable-diagnostics` | 2026-12-09 |
| TASK-040 | [Telemetry consistency and measurement integrity](#task-040--telemetry-consistency-and-measurement-integrity-checkpoint) | `feat/imp-040-telemetry-consistency` | 2026-12-09 |

Record the full SHA and branch availability. Describe staged and unstaged changes and worktree access. Publish the checkpoint on the authorized branch or in the official tracker. If a session stops unexpectedly, recover the most recent accessible checkpoint using the [protocol](PROTOCOL.md).

## TASK-026 — MCP contract audit checkpoint

- Date — 2026-12-08.
- Base — fetched and verified `origin/main` at `55663980ef73ed18c4138770c354536d9747b00d`, merge commit for PR #28; branch `docs/mcp-contract-audit`.
- Scope — diagnostic-only review of third-pilot MCP usability and contract evidence. No runtime/schema/Skill/knowledge changes, browser or official benchmark. No Almost Works artifacts or real user session data accessed.
- Reproductions — temporary synthetic fixtures, official SDK `mcp==1.30.0`, Linux CPython 3.12.14, STDIO child process. Low-level session store and derived index were under a temporary directory. Observed start cross-field and sanitizer schema discrepancies; `Target.id` regex; path evidence rejection and generic `string` hint; unregistered candidate rejection; literal oracle-source check; scope prose not enforced as a deny token; and stop recommendation when no opportunities are recorded. Omitted observations and `null` were accepted by `explore_next` on the verified revision, leaving the reported pilot rejection unresolved.
- Test validation — `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -q tests/integration/test_exploration_workflow_stdio.py tests/integration/test_session_stdio_regression.py tests/integration/test_session_mcp.py tests/integration/test_sessions.py`: 80 passed in 30.37s. Coverage output was generated by this selected run and is not a project full-suite gate.
- Artifacts — `docs/MCP_CONTRACT_AUDIT.md`; proposed improvements IMP-029–034 in `docs/IMPROVEMENTS.md`; task/handoff/project-state updates. Temporary scripts remain outside repository in `/tmp`.
- Validation — `python3 -I scripts/validate-template.py` and `git diff --check` passed. Source links, reported-vs-reconstructed labeling and scope were checked against the source and test fixtures.
- Delivery — docs-only commit `368b0e9c40120816a43e4a8f45afea7312d9736d` is on private [PR #29](https://github.com/DouglasScholl/BugAtlas/pull/29). All eight hosted checks pass: Python 3.12/3.13/3.14, Linux/Windows/macOS distribution, template structure and PR evidence. No independent review is recorded.
- Pending — authorized independent review.
- Next action — keep PR #29 unmerged until independent review permits; do not implement corrective actions in this task.

## TASK-001 — Plan

- Date and time — 2026-11-30T13:50:51-03:00.
- Reference — `chore/repository-bootstrap` at template commit `fd8a3b45876899a40aded8dad469eb4d4eb95376`.
- Scope — preserve template paths and Git conventions, create the Python scaffold and CI, validate the supported interpreters and prepare the handoff.
- Verification — confirmed template identity and source tree through GitHub. Repository generation returned HTTP 403.
- Next action — implement and validate locally while repository creation is pending.

## TASK-001 — Local validation

- Date and time — 2026-11-30T13:56:56-03:00.
- Reference — `1a040ad96608bc508631f451bc60c80ed7960f49` on `chore/repository-bootstrap` in the local checkout.
- Completed stage — package scaffold, locked toolchain, architecture and contributor docs, roadmap, and Python CI configuration.
- Validation — uv 0.13.9 installed from the lock on CPython 3.12.14, 3.13.5 and 3.14.10. On each, Pytest passed one test with coverage of both metadata statements, Ruff lint and formatting passed, and Mypy reported no issues. The wheel installed in a clean environment. The inherited and current structure validators passed, and actionlint 1.7.12 accepted both workflow files.
- PR evidence — the inherited validator accepted a populated bootstrap PR body, and the updated validator accepted its English equivalent. Both used local GitHub event fixtures.
- Remaining work — create and verify the private GitHub repository, push the branch, open the PR and complete hosted CI and review.
- Next action — follow the recovery steps in the [handoff](HANDOFF.md#task-001--repository-bootstrap).

## TASK-001 — Repository verification

- Date and time — 2026-11-30T14:05:05-03:00.
- Reference — `chore/repository-bootstrap` at replayed commit `bdaba0727c911f98038ed2a9ce160801d033d36b`.
- Completed stage — the owner created `DouglasScholl/BugAtlas` as a private repository from the verified template. Confirmed `main`, Issues and an active inherited Actions workflow. Verified that the generated base tree matches the source template and that the replayed branch tree matches the original local implementation.
- Remaining work — push, PR, hosted CI and independent human review. The GitHub integration received HTTP 403 for administrative settings.
- Next action — open and validate the bootstrap PR. See the [handoff](HANDOFF.md#task-001--repository-bootstrap).

## TASK-001 — Hosted validation

- Date and time — 2026-11-30T14:07:49-03:00.
- Reference — `d19e1430df6dcbbf77127467d4e613cabd498e7d` in [PR #1](https://github.com/DouglasScholl/BugAtlas/pull/1).
- Completed stage — the remote branch was pushed and the PR opened against `main`. The structure and PR evidence checks passed. The lint, formatting, type and test steps passed on Python 3.12, 3.13 and 3.14. [Template run](https://github.com/DouglasScholl/BugAtlas/actions/runs/46469568902) · [Python run](https://github.com/DouglasScholl/BugAtlas/actions/runs/46469569017)
- Remaining work — branch protection and independent human approval. A branch protection update returned HTTP 403. The PR author is the only collaborator registered.
- Next action — verify checks on the current PR head and complete the [handoff steps](HANDOFF.md#task-001--repository-bootstrap).

## TASK-001 — Post-merge verification

- Merge time — 2026-11-30T14:08:41-03:00.
- Reference — `d72f632331b2c9783149d02bd0fa0760b2957a38` on `main`. [PR #1](https://github.com/DouglasScholl/BugAtlas/pull/1)
- Validation — the PR's five checks passed on its final head. The push to `main` passed the template structure check and the three Python quality jobs. The PR evidence job applies to PR events. [Template run](https://github.com/DouglasScholl/BugAtlas/actions/runs/46469960307) · [Python run](https://github.com/DouglasScholl/BugAtlas/actions/runs/46469960472)
- Remaining work — GitHub returned an empty PR review history and reported `main` as unprotected. Record the independent review and configure repository safeguards before marking TASK-001 complete.
- Next action — follow the [handoff](HANDOFF.md#task-001--repository-bootstrap).

## TASK-002 — Local verification

- Base — `781c20ae5348d67ef09e547b278785807b46365d`. Phase 01 checks passed before editing.
- Stages — `8b034c8` implements models, validation, and CLI. `be219e7` adds the source catalog. `48244a0` adds tests. `aa9ae89` adds the catalog validation step to the Python CI matrix.
- Checks — locked installation, Ruff, strict Mypy, the standalone knowledge validator and 34 tests passed on Python 3.12.14, 3.13.18 and 3.14.10. Catalog statistics reported 100 active patterns and 25 active heuristics, all schema 1.0.
- Coverage — 251 of 252 knowledge-layer statements (99.60%) and 297 of 298 package statements (99.66%) on Python 3.12.14.
- Other verification — the template validator and actionlint 1.7.12 accepted the tree and workflow configuration. The built wheel installed in a clean virtual environment and its CLI validated the source catalog from outside the checkout with `--root`.
- Integration attempt — push accepted on the feature branch. GitHub API access returned HTTP 403 during PR creation. The proposed PR evidence passed the base validator locally.
- Open at that checkpoint — PR creation, hosted CI, workflow approval and independent human review.

## TASK-002 — Integration and remediation

- Integrated reference — `27b07e557c4cf282f6f39217205a17f2ed942e06` on `main`, from [PR #3](https://github.com/DouglasScholl/BugAtlas/pull/3).
- PR checks — [Python 3.12, 3.13 and 3.14 passed](https://github.com/DouglasScholl/BugAtlas/actions/runs/46487253581). The template structure check passed and the evidence check [failed before the merge](https://github.com/DouglasScholl/BugAtlas/actions/runs/46487253639) and [failed again later](https://github.com/DouglasScholl/BugAtlas/actions/runs/46488167321).
- Post-merge checks — [Python passed on all three versions](https://github.com/DouglasScholl/BugAtlas/actions/runs/46487309258). [Template structure passed](https://github.com/DouglasScholl/BugAtlas/actions/runs/46487309516) and the PR-only evidence job was skipped on the push.
- Remediation — record the compatibility rule, link dispositions and priority semantic observations in the [catalog contribution guide](../../knowl…19960 tokens truncated… investigation with spontaneous provenance; requires a current authorized surface, saved same-surface observations, and evidence handles already present on those observations. It records expected behavior/source, actual behavior, confidence, uncertainty and reproduction. It starts for validation but creates no outcome or finding. See [ADR 0029](../decisions/0029-spontaneous-investigation-registration.md).
- Test coverage — official MCP SDK STDIO and a temporary SQLite store use fictional parcel data. The journey checks authorized condition discovery, invalid/missing evidence, unauthorized target/component/operation, explicit condition exclusion, revision conflict, retry after client/server restart, two distinct defects on one surface, one confirmed and one inconclusive outcome, and finding presence in the final checkpoint. No low-level fallback occurs.
- Measurements — 13 tool calls: 7 accepted, 6 intentional rejections, 1 recovery, 0 low-level fallback; 9,499 request bytes and 12,245 response bytes. Final published schemas total 33,649 B; `explore_next` is 12,486 B. Full artifact and method: [contract regression baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094105--imp-037-spontaneous-registration). Byte totals do not imply model-token savings.
- Review fixes — merged evidence is rejected before either `record_result` or `record_outcomes` commits if it would exceed eight distinct handles; the session stays readable and the investigation stays in progress. Planner associations now persist as candidate aliases while retaining manual spontaneous provenance. Candidate IDs resolve to the linked investigation for outcomes, details, adaptive history and planning. Bundle validation accepts the exact discovery evidence recorded before a result.
- Validation — Linux CPython 3.12.14: 419 tests passed in 288.65 s at 88% coverage (6,113 statements). Ruff lint/format, Mypy (35 source files), six Skills and 52 scenarios/11 dimensions, 102 patterns/26 heuristics, 32 rules, hypothesis smoke, template, package-resource sync, 661-path collision scan, and full MCP contract regressions passed. On the review-fix head, wheel/sdist built at 410,338/264,345 B; archive validation, isolated installs, MCP/doctor smoke, `uv tool install`, and `uvx` passed. Actual Codex-client compatibility was not verified.
- Delivery — implementation commit `cbc1515` and review-fix commit `9bdd9ab` are pushed to open [PR #41](https://github.com/DouglasScholl/BugAtlas/pull/41); both inline review threads are answered and resolved. GitHub Actions remains owner-disabled; hosted CI and independent human review are not claimed.
- Next action — await independent review and repository policy. Keep the PR unmerged pending review.

## TASK-039 — Actionable and safe MCP diagnostics checkpoint

- Date/base — 2026-12-09; branch `feat/imp-039-actionable-diagnostics`, based on PR #41 merge `ae78438cfe7226f6ee228bd9e22410664ee53c95`.
- Scope — Phase 09.4.10.6 / IMP-039 only. No historical pilot DB, Almost Works, target app, seeded defect, ground truth, browser, telemetry measurement (IMP-040), success payload optimization (IMP-041), new public MCP tool or planner redesign.
- Confirmed deficiency — sanitized URL in `scope.environment` was rejected but exposed only generic contract/type guidance. Validation and service domain failures also crossed separate adapter translations. Pilot 04 retained no rejected arguments, so exact causes for its 11 rejections remain unknown.
- Design — shared safe translator and additive detail fields within the existing MCP error transport. It maps known sanitization categories, missing/unknown/type/value/combination/limit classes, domain codes, field paths and safe recovery. No rejected values or arbitrary exception messages are echoed. Authorization exclusions and validation remain strict. See [ADR 0030](../decisions/0030-actionable-safe-mcp-diagnostics.md) and [MCP diagnostics](../MCP_DIAGNOSTICS.md).
- Synthetic contract tests — official MCP SDK real STDIO with temporary SQLite checks URL, maximum length, wrong type, multiline, controls, credential-like content, unknown/missing fields, incompatible mode, authorization ambiguity, candidate/evidence identifiers, missing write guards, evidence/pagination limits, revision and idempotency conflicts, relationship correction, zero rejected-write persistence and fictional marker absence from tool response/session/telemetry. The correction journey is a three-call scripted subjourney (start, rejection, correction), with one recovery attempt; it is not autonomous-agent evaluation or historical replay. A separate injected in-process report failure validates post-commit `partial_finish` semantics.
- PR review correction — a synthetic in-process revision-boundary regression now proves candidate registration at 499 is reported as committed when the next progress write is rejected by `session_limit`; it checks the candidate remains saved as `planned` and directs recovery from the checkpoint without duplicate registration.
- PR review validation — Linux CPython 3.12.14 full suite: 425 passed in 291.56 s at 89% coverage (6,233 statements); focused recovery cases, Ruff, format, strict Mypy and `git diff --check` passed. Hosted Actions remains owner-disabled.
- Measurements — unchanged IMP-035 schema capture: start 14,203 B, explore_next 12,486 B, record_outcomes 5,314 B, finish 1,646 B; total 33,649 B before/after. Eighteen synthetic rejection calls across diagnostics fixtures, zero unintended mutations, and zero marker disclosure across response/session/telemetry. Nine diagnostic payloads: 428, 348, 287, 407, 426, 452, 381, 457 and 482 B (maximum 482). Bytes are not token consumption.
- Validation — Linux CPython 3.12.14 full suite: 424 passed in 293.80 s at 89% coverage (6,204 statements). Ruff, format, strict Mypy (42 source files), Skills (6/52 scenarios), knowledge (102 patterns/26 heuristics), rules (32), hypothesis smoke (44 fixtures/7 cases), template, package-resource/release metadata, 661-path collision scan, wheel/sdist archive checks and isolated MCP/doctor/`uv tool install`/`uvx` smokes passed. Wheel 416,553 B; sdist 269,943 B; installed code/resources 1,068,781 B.
- Delivery — implementation commit `7ec566d391332b19704a60e65782977f0c015574` and documentation commit `2a5e23062296d47810faa568e94275425b1f9d5e` are pushed to private [PR #42](https://github.com/DouglasScholl/BugAtlas/pull/42), initially opened at the latter SHA. PR remains open/unmerged; review decision and checks are empty. GitHub Actions is owner-disabled. Keep unmerged pending independent review; actual Codex-client compatibility is unverified.

## TASK-040 — Telemetry consistency and measurement integrity checkpoint

- Date/base — 2026-12-09; branch `feat/imp-040-telemetry-consistency` from confirmed PR #42 merge `bae0b7499c0171896a87ae2537a554273a4ac906`.
- Scope — Phase 09.4.10.7 / IMP-040. No historical database, Almost Works application or ground truth, external browser/provider instrumentation, new high-level MCP tool, broad response optimization, UI, Context Engine, new pilot or actual client integration claim.
- Confirmed findings — Pilot 04 retrospective identified missing telemetry enrichment in `finish_exploration`. SDK-generated rejected envelopes are outside the dispatch boundary where BugAtlas serializes successful tool results; their result size is unavailable. Historical request bodies/rejection causes are not reconstructed.
- Design — common enrichment attaches one shared telemetry summary to checkpoint, report and finish. Snapshot fields state persisted-before-current-call and in-flight exclusion. SQLite adds a backward-compatible response-size reason column, labeling legacy NULL values. No-session-event and incomplete storage states return unavailable rather than measured zero. Diagnostic JSON, structured tool result JSON and protocol/transport bytes have distinct meanings. See [ADR 0031](../decisions/0031-telemetry-measurement-boundaries.md).
- Measurement — physical calls are counted once at `BugAtlasMCP.call_tool`; internal helpers do not count independently. Exact idempotent replays remain new physical events. Known session references are attributed; pre-session validation and unknown-tool calls remain unattributed. SDK result payload bytes are measured only when present; request/result bodies are never persisted.
- Synthetic journey — official Python MCP SDK STDIO and disposable SQLite with fictional records: 10 external-counter calls = 10 persisted event rows; 7 accepted / 3 rejected; 8 attributed / 2 unattributed; 3,709 request bytes measured; 38,558 structured-result bytes across 7 measured responses; 3 response sizes unavailable with `sdk_error_envelope_outside_dispatch_boundary`; finish snapshot 6, next snapshot 7, final persisted session total 8; one harness-counted recovery replay; zero unexpected mutations and telemetry write failures. This is telemetry validation, not a benchmark.
- Compatibility/performance — four high-level input schemas remain unchanged and total 33,649 bytes by the IMP-035 SDK capture method. Telemetry summaries were 589–591 compact JSON bytes in the fixture. After correcting paired arithmetic, a five-by-twenty-call local in-memory SDK microtest measured 12.7126 ms/call median without telemetry and 14.8364 with it; median within-pair delta 2.0965 ms (+16.46% median paired relative difference). It is noisy synthetic timing, not causal or production performance evidence. Wheel/sdist: 417,855 / 271,200 bytes; both archive validations and outside-checkout MCP/doctor/uv-tool/uvx smokes passed.
- Review correction — the original script subtracted independent medians. It now calculates enabled-minus-disabled within each repetition before taking the median. A check using the reviewer’s `[1,100,101]` / `[2,3,102]` example produced pair deltas `[+1,-97,+1]` and median `+1 ms`.
- Privacy/recovery — fictional sensitive marker regression verifies exception text is not persisted. Telemetry write failure after the handler leaves a successful handler result successful; summary failure returns an explicit unavailable reason. Existing partial finish and restart/replay tests pass.
- Validation — Linux CPython 3.12.14 full suite: 430 passed in 331.06 s at 89% coverage (6,263 statements). Focused telemetry plus real-STDIO tests: 17 passed. Ruff lint/format, strict Mypy (42 files), template validation, 667-path collision scan, six Skills, 52 evaluation scenarios/rubric structure, package resource synchronization, schema capture, distribution archive validation and outside-checkout smoke passed. After the review-statistic correction, the in-memory microtest, Ruff lint/format, strict Mypy and `git diff --check` passed again.
- Integration limits — owner-disabled GitHub Actions and independent human review remain pending. Official SDK STDIO is not actual Codex-client validation. No model tokens, provider cost, browser calls, external MCP calls, host execution time or agent reasoning time are observed.
- Delivery — code commit `7479168d452c60eb363c191aeedf818b72fd27aa`, documentation commit `cbfdd5510c2753fa934a17161cc7d463adfba4c1`, and review correction `9b89009` are pushed to private [PR #43](https://github.com/DouglasScholl/BugAtlas/pull/43) against confirmed base `bae0b7499c0171896a87ae2537a554273a4ac906`. The automated review thread was answered and resolved. PR remains open/unmerged; no independent human review or hosted checks are recorded.

## TASK-041 — MCP response efficiency and progressive disclosure checkpoint

- Date/base — 2026-12-09; `feat/imp-041-mcp-response-efficiency` from confirmed PR #43 merge `9e9cc70ea81dd648133343611bacf2bfafb24841`.
- Scope — IMP-041 only. No new MCP tool, persistence/schema migration, planner redesign, external browser/client integration, token accounting, benchmark, Almost Works or historical pilot database use.
- Finding — shortlist and later candidate detail repeated procedure/variation/selection narratives. Candidate identity/origin, state, exact oracle, eligibility, authorization, current revision, budget, lifecycle, evidence references and next action are retained. Finish/report payload was not reduced because its checkpoint content carries authorization, lifecycle, gaps, findings, telemetry and recovery data.
- Decision — ADR 0032 adds an explicit `response_profile` to `explore_next`, default `standard`, opt-in `compact`; same typed output envelope, explicit omitted-sections list, current auth scope/digest and stable-ID full detail. The normal exploratory-testing Skill uses compact for shortlists. Full detail requests still return the full candidate.
- Before — official Python MCP SDK STDIO, fictional fixtures, temporary SQLite, 33,649 input-schema B. The saved [baseline artifact](../../evaluation/response-efficiency/phase-09-4-10-8-before.json) records representative calls and operation sizes.
- After — 24-call equivalent journey request/result bytes 10,005/78,280 → 10,063/77,768; combined 88,285→87,831 B (−454; −0.51%). Physical calls 24→24; accepted/rejected 17/7→17/7; recovery 3→3; detail retrieval 1→1; low-level fallbacks 0→0. Shortlist 6,427→5,910 B (−8.04%); full detail 3,726→3,720 B. Five-call equivalent journey saves 58 combined bytes. Four input schemas add 295 B (33,649→33,944; +0.88%). See [after artifact](../../evaluation/response-efficiency/phase-09-4-10-8-after.json).
- Authorization/state — compact STDIO checks assert persisted digest and scope/exclusions, discovery policy, active lifecycle, budget, candidate origin/state/eligibility, exact oracle, omitted fields, full detail retrieval, spontaneous registration, revision behavior, evidence and persisted findings. Compact response generation does not add a write. Existing partial mutation/recovery tests remain active.
- Review correction — compact metadata now uses the already revision-checked `SessionExport`; the projection raises `revision_conflict` if snapshot and response revisions differ. A stale-snapshot regression and all 14 focused exploration-workflow STDIO tests pass; Ruff, formatting and strict Mypy pass. Byte measurements are unchanged.
- Validation — Linux CPython 3.12.14 full suite: 430 passed in 301.43 s at 89% coverage. Focused workflow STDIO: 13 passed; compact profile in telemetry reconciliation: 1 passed; contract/diagnostics/telemetry subset: 21 passed. Ruff, formatting, strict Mypy, six Skills (52 evaluation scenarios), knowledge, hypothesis, template, resource sync, case-collision, wheel/sdist validation and outside-checkout smoke passed.
- Limits — rejected response bytes are unavailable under the IMP-040 SDK boundary and never summed as zero. Bytes are not tokens, provider cost or actual context use. Scripts do not establish autonomous-agent effectiveness. Hosted CI, independent human review and actual Codex compatibility are unverified.
- Delivery — implementation `334d45f4d792d069e35a33a81de2409bfc487a22` and documentation `33cf58a0d934277fc4e9e185994674849c0a132f` are pushed to private [PR #44](https://github.com/DouglasScholl/BugAtlas/pull/44), open against `main` at confirmed base `9e9cc70ea81dd648133343611bacf2bfafb24841`. Independent review and hosted CI remain unverified.

## TASK-042 — Integrated validation checkpoint

- Date/base — 2026-12-09; source snapshot verified at confirmed PR #44 merge `72af46b8c95f20356a18b8a0d68234e0156d626a`.
- Scope — IMP-042 verification only. No Pilot 05, formal benchmark, historical data, Almost Works, real corporate data, global Codex config changes, hidden target materials in evaluated-agent context, or feature work.
- Local evidence — full suite 431 passed in 315.17 s at 89%; Ruff, format, Mypy, skill/catalog/rule/hypothesis/template checks and wheel/sdist archive/install smokes passed. Installed wheel integration: seven selected SDK/STDIO cases passed in 21.82 s.
- Codex CLI attempt — `codex-cli 0.172.0-alpha.2` was available and reported logged in. The only invocation failed before MCP initialization because the app-server could not write its state under the read-only Codex home. MCP attempts/rejections/diagnostics, sessions/events, browser calls and interventions are all zero because execution never started; these are unavailable measurements, not successful zero-work validation. No credential copy or permission bypass was attempted.
- Browser and behavior — Chromium and Playwright Python are installed but no browser MCP/counter was attached. Actual Codex schema exposure, start behavior, real agent workflow and spontaneous discovery were not exercised. Spontaneous discovery remains unexercised; the SDK registration test is scripted.
- Measurements — the separate IMP-040 scripted fixture reconciles 10 physical client-counted MCP calls to 10 events: 7 accepted, 3 rejected, 8 attributed, 2 unattributed, 3,709 request B, 38,558 measured structured-result B, 3 unavailable error sizes, 1 harness recovery, 0 low-level fallbacks. Finish/current-call snapshot rules remain unchanged.
- Persistent artifacts — [report and IMP traceability](../IMP_042_INTEGRATED_VALIDATION.md), [Codex runbook](../CODEX_CLIENT_VALIDATION_RUNBOOK.md), [readiness and blockers](../PILOT_05_READINESS.md), [installed SDK fixture](../../scripts/validate-installed-integration.py), agent-only start/workflow prompts and evaluator-only notes under `evaluation/imp-042/`.
- Gate — exploratory Pilot 05 PENDING; formal comparative benchmark FAIL/NO-GO. No threshold or adjudication change.
- Workspace blocker — `.git/index.lock` creation failed with read-only filesystem. The task branch, commits, push, PR, hosted CI and independent review could not be completed in this mount. Next action: reopen this workspace's changes in a writable task checkout based exactly on the confirmed base, rerun affected checks, commit, and open a review PR. Do not start Pilot 05.
