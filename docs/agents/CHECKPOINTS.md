# Checkpoints

## TASK-057 — Routine start recovery

- PR #64, branch `orchestrator/bugatlas-11/start-statement-ergonomics`, workspace `BugAtlas`. Base `05e36b0`, recovered head `3357b15`, correction `82bc095`.
- Reconstructed cases from the 13 December operator account. No qa-lab-2 transcript here. Direct seven-cause and raw multibyte-key diagnostics measured 1,836 and 1,680 escaped bytes before correction. The server already shortened top-level keys. See the PR for validation and review of the exact head.
- Pending independent review and supervisor integration. R6 practical acceptance remains open in draft #60. Keep legacy as default and R7 suspended.

## TASK-056 — Routine catalog restriction

- Base — `origin/main` at `4a9ac657493bffad7a0072dfb5f9b289f9713580`.
- Branch — `orchestrator/bugatlas-catalog/qualified-catalog`.
- Cause — shared stem `catalogo` made a known-defects prohibition conflict with the allowed product catalog. URL and environment-length rules were already enforced; the diagnostic and Skill did not state the field and the 100-character limit.
- Validation — fictional fixtures; unit, diagnostic, skill-budget and routine STDIO checks. Original pilot payloads were not stored.
- Review — `c03ef7f9` was approved and a P1 remained: "catalogs or invoices" passed because the second object counted as a qualifier. Coordinated objects are matched separately.
- Integration — `DONE`. PR #63 merged as `05e36b0` (head `e15be6d`, [review history](https://github.com/DouglasScholl/BugAtlas/pull/63)).

## TASK-047 — Effectiveness and usability recovery

- Base — verified current `origin/main` at `a404bcdb13cb3b28bd5866abf5a4981e7c596757`.
- Implementation — `30f44e1` contextual planning and outcomes, `19412df` guided setup and versioned private artifacts. Follow-up changes and evidence are on `feat/phase-09-7-effectiveness`.
- Recovery — use the [report](../PHASE_09_7_RECOVERY.md), the published schema fingerprints and the [local test instructions](../PHASE_09_7_LOCAL_ACCEPTANCE.md).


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
| TASK-043 | [Independent browser call accounting](#task-043--independent-browser-call-accounting-checkpoint) | `feat/phase-09-4-10-9b-browser-accounting` | 2026-12-10 |
| TASK-044 | [Phase 09.6.5 catalog integration and validation](#task-044--phase-0965-catalog-integration-and-validation-checkpoint) | `feat/phase-09-6-5-catalog-expansion` | 2026-12-10 |
| TASK-045 | [Phase 09.6.6 contextual applicability gate](#task-045--phase-0966-contextual-applicability-gate-checkpoint) | `feat/TASK-045-contextual-applicability` | 2026-12-10 |
| TASK-046 | [Phase 09.6.7 practical readiness](#task-046--phase-0967-practical-readiness-checkpoint) | `docs/TASK-046-phase-09-6-7` | 2026-12-10 |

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
- Remediation — record the compatibility rule, link dispositions and priority semantic observations in the [catalog contribution guide](../../knowledge/README.md#pattern-and-heuristic-links) and [review](../KNOWLEDGE_REVIEW.md#phase-021-review). A fresh run of the project suite is tracked on the corrective PR.
- Open items — there was no submitted review on PR #3 and GitHub reported `main` unprotected when rechecked. The owner should confirm branch safeguards and arrange independent review. Phase 03 remains pending.

## TASK-003 — Retrieval verification

- Base — `91a78124d37db25fdf894888f4701196f5b16767` from PR #4. The source catalog validated with 100 active patterns and 25 active heuristics across 12 categories.
- Baseline portability — corrected two test expectations for the existing POSIX-style diagnostic paths. All 35 Phase 02 tests passed on Windows after the correction.
- Stages — context normalization, local index, retrieval and CLI, isolated tests, evaluation and CI. See the [evaluation results](../RETRIEVAL_EVALUATION.md).
- Local verification — 44 tests passed on Windows with CPython 3.12.0. The four new retrieval modules covered 441 of 455 statements. The installed wheel successfully built and queried the index from outside the checkout with explicit locations.
- Next action — confirm hosted checks and applicable safeguards on the reviewed head. See the [handoff](HANDOFF.md#task-003--contextual-knowledge-retrieval).

## TASK-004 — MCP verification

- Base — Phase 03 merged through [PR #5](https://github.com/DouglasScholl/BugAtlas/pull/5).
- Local evidence — validated 100 patterns and 25 heuristics and ran the official SDK STDIO demonstration with MCP 2025-11-25. See [actual responses and timings](../../evaluation/mcp-stdio.json).
- Tests — 49 passed on Windows with CPython 3.12.0. MCP adapter coverage was 221 of 230 statements (96.09%). The repository-root server and installed local wheel both negotiated the same protocol over STDIO. Wheel packaging requires an explicit external YAML catalog.
- Review — use the [handoff](HANDOFF.md#task-004--mcp-stdio-adapter) and the current PR checks.

## TASK-005 — Skill validation

- Base — `5f2aef1ec59526ecdf576731fc08dee5ddbc7102` on the private repository's `main`, with a clean checkout before the changes. [Phase 04 PR](https://github.com/DouglasScholl/BugAtlas/pull/6)
- Baseline — Linux, CPython 3.12.14, SQLite 3.53.1. All 49 original tests passed. Ruff lint and format, strict Mypy, repository template validation, catalog validation, index build and validation, retrieval smoke and official MCP SDK STDIO smoke passed.
- Audit context — Phase 02 catalog entries retain their independent review requirement. Phase 03's author-labeled hybrid result tied lexical recall at five, with lower MRR. Phase 04's PR was merged and its review history was empty when checked. These limits inform the skills' guidance on applicability and evidence. [Catalog review](../KNOWLEDGE_REVIEW.md) · [Retrieval evaluation](../RETRIEVAL_EVALUATION.md)
- Phase 05 — 102 tests passed on CPython 3.12.14 with 301 of 304 utility lines covered (99.01%) and 1,287 of 1,312 statements overall (98.09%). Ruff, formatting, Mypy, template validation and both skill CLI checks passed. Upstream `skills-ref` at `83021e2` accepted six of six skill directories.
- Additional checks — 102 tests also passed on CPython 3.13.5 and 3.14.10. Actionlint 1.7.12 accepted both workflows. A clean wheel install validated the suite, a standalone skill, evaluation fixtures and the catalog from outside the checkout.
- Behavioral status — fixtures and rubric validated, with 68 applicable reviews pending and four inapplicable comparisons. The three documented workflows are illustrative. Agent and Playwright execution remain unverified.
- Follow-up — check the hosted current-head CI and independent human review before integration. See the [handoff](HANDOFF.md#task-005--agent-skills).

## TASK-006 — Heuristic engine verification

- Base — `60d98da7a9d4feaa3a3f584061b61306fe884ac6` on the private repository's `main`. GitHub confirmed the Phase 05 merge. Its PR review history was empty at entry.
- Predecessor validation — Linux CPython 3.12.14, SQLite 3.53.1. All 102 baseline tests passed, along with catalog, skill and fixture validation, retrieval and official SDK STDIO smoke tests, Ruff, strict Mypy and template validation. The Phase 02 review and Phase 03 retrieval limitations remain recorded. [Catalog audit](../KNOWLEDGE_REVIEW.md) · [Retrieval results](../RETRIEVAL_EVALUATION.md)
- Implementation — separate declarative catalog of 32 rules, deterministic candidate admission, ranking and explanation, CLI and MCP integration. The existing indexes and skills fallback paths remain available through their normal entry points.
- Local checks — 145 tests passed. Linux CPython 3.12.14 recorded 403 of 403 statements covered in the engine, hypothesis contracts and rule validator. The complete package covered 1,838 of 1,879 statements (97.82%). Ruff, strict Mypy, actionlint, repository template validation and all smoke checks passed. The official SDK negotiated STDIO and exercised all three new tools and sanitized errors.
- Evidence — the [evaluation](../../evaluation/hypotheses/README.md) reports three executed arms on 44 authored cases, including 30 held out. The [worked CLI records](../../evaluation/hypotheses/examples.json) include full provenance and rejected and incomplete outcomes.
- Integration — pending the current head's hosted checks and independent human workflow review. Rule quality and fixture judgments need semantic review.

## TASK-007 — Session verification

- Base — `06ee2888ce30c9178f52ee822546a9fc9dded12f` on private `main`. GitHub confirmed the Phase 06 merge and returned an empty review history for [PR #8](https://github.com/DouglasScholl/BugAtlas/pull/8).
- Baseline — 145 tests passed on CPython 3.12.14 with catalog, skills, behavioral fixture, rule, index, retrieval, heuristic and STDIO checks, plus Ruff, Mypy and template validation.
- Local validation — 219 tests passed on Linux with CPython 3.12.14. New session modules and adapters covered 1,119 of 1,198 statements (93.41%). The complete package covered 2,973 of 3,095 (96.06%). Existing checks, strict Mypy, Ruff and actionlint passed.
- Evidence — the [evaluation](../../evaluation/sessions/README.md) records lifecycle and portability checks and an executed two-process official SDK recovery of a fictional session.
- Integration — current-head hosted checks and independent workflow approval remain required. Recommendation usefulness still needs independent QA judgment.

## TASK-011 — Pilot hardening verification

- Base — repository HEAD at task start: `6c1d020`, clean branch `work`. Work is now on `fix/pilot-session-and-mcp-reliability`.
- Reproduction — official SDK MCP client reproduced generic pre-execution validation errors and confirmed that the advertised context update schema required a full summary. Controlled coverage with no explicit surfaces has a zero denominator by design. Original pilot storage and rejected payloads were unavailable.
- Implementation — see [verified findings and before/after error size](../PILOT_HARDENING.md). Changed the MCP adapter and session context contract, added a two-process STDIO regression, isolated the knowledge smoke demo's session store, synchronized the changed skill into package resources, and updated session guidance.
- Current-base verification — after syncing current main through PR #12, 228 tests passed on Linux CPython 3.12.14 with 3,240 of 3,520 statements covered (92%). Ruff, formatting, strict Mypy, package resource validation, catalog/rule/skill fixtures, hypothesis and retrieval smoke, index validation, official MCP and session demos, and template validation passed. Linux wheel/sdist build, archive validation, isolated install smoke, uv tool install and uvx passed.
- Pull request — [PR #13](https://github.com/DouglasScholl/BugAtlas/pull/13) merged at `3029dd68e5b5335e5b70679df9fd72613ed16a96`. Python 3.12/3.13/3.14, Linux/macOS distribution install, and template checks passed. Windows failed in “Install and smoke test outside the repository”; retrieved job log confirms the `cp1252`/U+03A9 stdout encoding error also seen on PR #14. PR review history was empty; retain as a governance follow-up.
- Next action — TASK-013 carries the CI fix and follow-up review.
## TASK-010 — Packaging and installation experience

- Base — branch `feat/distribution-and-installation` from checkout `6c1d020` on Phase 07.
- Phase prerequisites — Phase 09.1 and 09.2 records are now present on `main` through PRs #10 and #11.
- Implemented — wheel resources, platform paths, startup defaults, skills CLI, doctor,
  distribution validators, isolated smoke runner, Linux/Windows/macOS CI matrix, manual
  private release-preparation workflow, bilingual docs and ADR 0011.
- Local validation — Linux, CPython 3.12.14, SQLite 3.53.1: 227 tests passed in 79.62s;
  Ruff lint/format and Mypy passed. Resource sync and archive integrity validation passed.
  pip installed both wheel and sdist outside the checkout in a path with spaces and `Ω`;
  catalog, rules, retrieval, hypotheses, session persistence/report, skill install/removal,
  doctor, index startup, and official MCP SDK initialization, discovery and invocation passed.
  `uv tool install` and `uvx` passed for both local artifacts; pipx passed for the wheel. The
  repository developer environment remains usable.
- Artifacts — wheel 305,677 bytes; sdist 171,414 bytes; uncompressed archive contents 661,965
  and 645,708 bytes respectively. Installed Python files and resources total 629,863 bytes;
  including generated bytecode the installed package totals 1,010,706 bytes. Four direct
  runtime dependencies are declared (32 transitive dependencies in the resolved tree).
- Performance — wheel/sdist index construction 1.063/1.073s; first MCP startup 1.767/1.748s;
  subsequent startup 1.626/1.775s; doctor 1.558/1.582s. These are single-run smoke timings,
  not a benchmark claim.
- Diagnostic evidence — clean `doctor --format json` returned `ok: true`, all required checks
  `ok`, Playwright prerequisite `optional`; it reported version 0.1.0.dev0, 100 patterns,
  25 heuristics, six skills, SQLite FTS5 3.53.1 and session schema 2.
- Hosted validation — pending. Only Linux was exercised locally; do not claim Windows or macOS
  until the matrix completes.
- Integration — [private PR #12](https://github.com/DouglasScholl/BugAtlas/pull/12) is open;
  GitHub had not reported workflow runs at checkpoint time. Merge is pending required checks
  and independent review. No public package/release occurred. PyPI lookup for `bugatlas`
  returned 404 on 2026-12-04, which does not reserve the name.
## TASK-009 — Phase 09.2 local validation (2026-12-04)

- Base — private `DouglasScholl/BugAtlas`, merged Phase 09.1 onboarding commit `6fd55d5`; work branch `docs/github-presentation-and-branding`.
- Assets — original SVG mark, light/dark wordmarks, README banner SVG/PNG, and social preview PNG. Verified SVG XML parses and PNG sizes are 1280 × 320 and 1280 × 640. The preview was visually inspected after correcting tagline spacing.
- Documentation — README, README.pt-BR, architecture diagram, fixture-labeled demo notes, contribution guidance, project state, roadmap, handoff, and GitHub manual settings guide.
- Local checks — `uv sync --locked`, Ruff lint and format, strict Mypy, skill validation (6 skills), behavioral fixture validation (24 scenarios), catalog validation (100 patterns and 25 heuristics), combination rules (32), hypothesis smoke (44 fixtures, 7 cases), retrieval smoke, official MCP STDIO smoke, two-process session recovery, index build/validation, template validation, issue YAML parse, XML parse for four SVGs, and `pytest` (219 passed; 96% package coverage).
- GitHub settings — repository visibility confirmed `PRIVATE`. `gh repo edit` for description and topics returned HTTP 403 `Resource not accessible by integration`; no settings changed. See [manual steps](../GITHUB_SETTINGS.md).
- Cleanup audit — no tracked source, tests, knowledge, evaluation fixtures, decisions, handoffs, or packaging files were removed. No tracked credential pattern or committed generated SQLite database was found. The largest tracked file is `uv.lock` (about 261 KB); the brand PNGs are about 39 KB and 24 KB. Before this task the checkout measured 152 MB and `.git` 1.6 MB. After removing the `.mypy_cache`, `.pytest_cache`, and `.ruff_cache` generated during validation, the checkout measures 142 MB and `.git` remains 1.6 MB.
- Hosted PR checks — on PR #11 head `aaf362f`, Python 3.12, 3.13, 3.14, structure, and PR evidence all passed. PR #11 is integrated. Independent review was not recorded and `main` is unprotected; preserve this governance gap for future changes.

## TASK-012 — Phase 09.4.3 verification

- Date — 2026-12-05.
- Base — private `main` at Phase 09.4.2 merge `3029dd68e5b5335e5b70679df9fd72613ed16a96`; branch `fix/exploratory-intelligence-refinement`.
- Evidence — generic storefront weaknesses reproduced using fictional context. Phase 09.4.2 baseline and revised evaluation use the same eight fictional cases and labels, recorded in `evaluation/intelligence/baseline.json` and `evaluation/intelligence/report.json`. Existing 36 retrieval-query labels and 44 hypothesis-case labels were held fixed; the complete revised retrieval and hypothesis reports are in `evaluation/retrieval-refinement.json` and `evaluation/hypotheses/refinement-report.json`.
- New intelligence fixture outcomes — development: P@5 .10→.20, recall@5 .167→.417, MRR .250→.417, nDCG@5 .148→.311, applicability precision .50→1.00. Held out: .10→.133, .278→.556, .139→.297, .172→.348, and .80→1.00 respectively. No duplicate hypotheses or explicit-exclusion violations; labels are author judgments.
- Existing retrieval set — held-out hybrid P@5/recall remained .175/.875, MRR .637→.646, nDCG .696→.704. Development hybrid metrics changed .183/.917/.667/.730 to .167/.833/.639/.688; record this regression. Existing 30-case held-out hypothesis suite retained 1.00 admission precision and zero scope violations; mean mechanisms changed 3.03→2.93, compact bytes 5,312.5→5,358, and median latency 11.782→11.553 ms in the final recorded run.
- MCP demo measurement — recommended path 3 calls / 8,454 structured JSON bytes after vs 3 / 8,437 before; six-call exploratory flow 12,390 vs 12,361 bytes; tool discovery 124,066 vs 123,146 bytes. JSON byte sizes are not token counts or agent-behavior evidence.
- Local quality — CPython 3.12.14, SQLite 3.53.1: `pytest` 233 passed, 92% package coverage. Ruff, format, strict Mypy, catalog (100 patterns / 25 heuristics), rules (32), skills (6), behavior fixtures (33), package resource sync, retrieval/hypothesis smokes and scale evaluations, intelligence report, MCP SDK smoke, index build/validation, cross-process session recovery demo and template validation passed.
- Limits — no independent label review or behavioral model execution; no browser, actual Playwright interaction, real-world defect discovery or tokenizer measurement. Existing development retrieval and response/latency regressions remain recorded. All scenarios are fictional. No Almost Works source, solution or ground truth was accessed.
- Git/PR — [PR #14](https://github.com/DouglasScholl/BugAtlas/pull/14) merged into `main` at `c6f78b5`. Python 3.12/3.13/3.14 and template checks passed; Linux/macOS package install passed. Retrieved Windows job log confirms `UnicodeEncodeError` from `cp1252` stdout while printing the path with `Ω`. See [WINDOWS_CI.md](../WINDOWS_CI.md). Independent review status remains a governance follow-up.

## TASK-013 — Phase 09.4.4 initial checkpoint

- Date — 2026-12-05.
- Base — current private `origin/main` at `c6f78b5aed9dbee230be6536e2f8fd98405e6611`, including merged PRs #12, #13 and #14. Working branch: `fix/windows-ci-installation-and-usability`.
- PR reconciliation — #12 merged from `feat/distribution-and-installation` at `523724f`; #13 merged from `fix/pilot-session-and-mcp-reliability` at `3029dd6`; #14 merged from `fix/exploratory-intelligence-refinement` at `c6f78b5`. All target `main` and appear in the expected ancestry. Preserve this integration sequence.
- Windows evidence — PR #13 run `47531096325`, job `145708227126`, and PR #14 run `47538117472`, job `145730032684`. Both built and validated distributions, then failed at the wheel `bugatlas index build` smoke command. Windows Server 2025 / CPython 3.12.10 used `cp1252`; `retrieval_cli._output` raised `UnicodeEncodeError` on U+03A9 from the temporary path. Exit code was 1. Details: [Windows CI findings](../WINDOWS_CI.md).
- PR #15 result — Windows run `47543354284`, job `145746373389`, passed `index build`, then hit a CP1252 `UnicodeEncodeError` in the harness's package-directory print. The harness now serializes the filesystem path as hex bytes. Follow-up run `47543809142` passed Windows job `145747797236`, Linux job `145747797025`, and macOS job `145747797266`; Python 3.12/3.13/3.14 and both template checks passed.
- Changes started — CLI stream fallback and regression test; smoke failure diagnostics; guarded legacy skill detection; dry-run migration authorization, backup and restoration; Codex default path; IMP-001–005 docs and ADR 0013.
- Local validation — Linux CPython 3.12.14: 244 tests passed, 91% package coverage; 19 targeted installer/encoding tests passed; Ruff check/format, strict Mypy, catalog/rule/skill/resource validation, hypothesis smoke, and template validation passed. Wheel and sdist built at 320,254 and 184,382 bytes. Outside-checkout smoke passed for both, including pip, uv tool install/uvx, doctor, skills, index, sessions, MCP SDK handshake and read-only installed resources.
- Status — the Windows package blocker passes on the latest PR head, and all current CI checks pass. PR #15 remains open pending independent review. Do not merge without that review or proceed to Phase 09.4.5.

## TASK-014 — Windows path-collision hotfix

- Date — 2026-12-06.
- Base — `main` at `b8c47bc3a71c639c6616905e76506a0533fe78b9`; branch `fix/windows-path-collision`.
- Defect — tracked `docs/INSTALLATION.md` and `docs/installation.md` collide on case-insensitive filesystems. The tracked-path audit found no other collision.
- Changes — retain one canonical installation guide and its current instructions; add private source-checkout and developer quality setup; update BugAtlas references; remove the lower-case duplicate; add a Python checker that compares all tracked path prefixes and run it in Python CI and the Windows package job. The Windows job also asserts a clean checkout.
- Windows smoke investigation — prior PR #13/#14 logs show checkout, archive builds and validation completed before CP1252 failed printing U+03A9. PR #15's first attempt reached install and index smoke before a second CP1252 output error. Available logs do not attribute those failures to the path collision.
- Local validation — Python 3.12.14; `uv sync --locked`; doctor passed; 244 tests passed at 92% coverage; Ruff lint/format, strict Mypy, catalog (100 patterns / 25 heuristics), rules (32), skills (6), fixtures (33), package resources, hypothesis smoke, retrieval smoke, index, MCP STDIO, session recovery, and template validation passed. Wheel and sdist built and passed outside-checkout installation smoke, including doctor, MCP, index, sessions, skills, and uv tool install/uvx.
- Hosted validation — PR #16 run 47596280834 passed the clean Windows checkout, collision scan, Windows/Linux/macOS package installs and smoke including doctor. Run 47596280800 passed Python 3.12/3.13/3.14; run 47596280768 passed both template checks. Independent review remains pending.
- Scope — Almost Works was not modified; benchmark work did not start. Repository remains private.
- Pull request — [private PR #16](https://github.com/DouglasScholl/BugAtlas/pull/16), implementation commit `3c99e08c2b4f2bdd49d1fb74a6d0326f089406b7`. Required hosted checks pass.
- Next action — obtain independent review on PR #16 before merging.

## TASK-015 — Observation and relationship engine

- Date — 2026-12-07.
- Base — verified `origin/main` at `b5d4892253d28098f9447d6fa2257f99707bcfa5`; branch `feat/observation-relationship-engine`.
- Changes — observation and variation contracts, provenance-aware relationship records, SQLite migration 3, revisioned batch service, deterministic structured-ID discovery, session export/import support, compact summary and fictional regression cases. Public MCP inventory unchanged. See [guide](../OBSERVATIONS.md) and [ADR 0014](../decisions/0014-observation-relationship-engine.md).
- Review fixes — automated review identified unbounded shared-data evidence references and parent-child discovery that could turn uncertain evidence into an observed relationship. Shared-data edges now cite one stable observation per target; parent-child edges ignore unknown/excluded children and carry the least certain cited provenance and confidence. Added regression coverage for 26 observations across two targets and unknown, excluded and hypothetical parent-child evidence.
- Local validation — Linux, CPython 3.12.14, SQLite 3.53.1: 264 tests passed at 92% package coverage; new observation models covered 99% of statements, session service 89%, and session store 82%. Ruff lint/format, strict Mypy, skill validation (6 skills, 33 evaluation scenarios), package-resource validation, catalog (100 patterns / 25 heuristics), combination rules (32), hypothesis smoke (44 fixtures / 7 evaluated cases), retrieval smoke, real MCP STDIO, cross-process session recovery, template validation and tracked-path collision scan passed. After a final self-reference guard adjustment, all 19 observation integration tests, Ruff, format and strict Mypy passed again.
- Package validation — Linux wheel (326,331 bytes) and sdist (189,943 bytes) archive checks and outside-checkout smoke passed. Both distributions passed install, index, skills, sessions and MCP checks; wheel/sdist index builds took 0.950s / 0.964s, first MCP startup took 1.578s / 1.492s, and doctor took 1.635s / 1.495s. uv tool install and uvx passed for both. Windows and macOS package checks are pending hosted PR CI.
- Payload — the fictional five-observation/one-relationship batch serialized to 1,843 bytes. Reporting and compact recovery take three service calls: read the session revision, submit one batch transaction, then read one compact summary.
- Commits — `468ec63df533e62d08c41a013f0293a2ebaa2524` (feature and tests); `4995ead43caf458415212fcce87b69eea96a18b7` (documentation); `f0c9c4ddcd7b3cb9f1cfb8e9bdbf501d41d9b1bf` (relationship evidence fixes).
- Hosted validation — [Python quality run 47722867150](https://github.com/DouglasScholl/BugAtlas/actions/runs/47722867150) passed on Python 3.12/3.13/3.14; [distribution run 47722867178](https://github.com/DouglasScholl/BugAtlas/actions/runs/47722867178) passed Windows/Linux/macOS package smoke; [template run 47722867171](https://github.com/DouglasScholl/BugAtlas/actions/runs/47722867171) passed both template checks. All three passed on PR head `93bd4bf9b6e317b2e8ab4880babeca89dd6ccea9`.
- Pull request — [private PR #18](https://github.com/DouglasScholl/BugAtlas/pull/18), against `main` at `b5d4892253d28098f9447d6fa2257f99707bcfa5`. Both automated review threads are resolved. No independent human review submissions are recorded; leave integration pending until review.
- Limits — tests verify model, transaction, provenance, scope and recovery structure; they do not measure defect discovery. Pilot evidence remains descriptive and does not establish comparative effectiveness.
- Open — record completed hosted results, obtain independent review, and keep integration pending until both permit merge.

## TASK-016 — Invariant and hypothesis engine

- Date — 2026-12-07.
- Base — verified `origin/main` at `cbc81de`, including merged PR #18; branch `feat/invariant-hypothesis-engine`.
- Changes — domain-independent applicability-aware invariant families, bounded input variation, three-source candidate generation, oracle provenance and uncertainty, explicit fallback states, deterministic deduplication and session snapshot integration. Public MCP inventory and existing catalog result representation are preserved. See [planner semantics](../HYPOTHESIS_PLANNER.md) and [ADR 0015](../decisions/0015-invariant-hypothesis-planner.md).
- Focused validation — the original 33 invariant and observation integration tests passed. After review fixes, CPython 3.12.14 full suite passed 280 tests at 92% package coverage; planner coverage was 95%, invariant definitions 98%, variation planner 94%, and snapshot reader 99%.
- Review and authorization fixes — query allowlists and exclusions filter observation candidates; each session observation is restricted by its target's component/operation scope; relationships citing out-of-scope targets are dropped; idempotency requires affirmative stated evidence; concrete fixture observations are independent of registry prerequisites.
- Local gates — Linux CPython 3.12.14: `uv sync --locked`; 280 tests passed at 92% package coverage; Ruff lint/format and Mypy passed; skills, skill evaluation, rules, catalog, previous hypothesis smoke, template, invariant evaluation and case-collision validators passed (572 tracked paths). Wheel (341,579 bytes) and sdist (203,600 bytes) archive validation and outside-checkout smoke passed, including install, doctor, index, MCP, sessions, skills, `uv tool install` and `uvx`.
- Offline evaluation — 8 development and 8 held-out fictional cases. Previous/new median candidate counts 5/5; family availability and contextual grounding 100%; zero duplicates and exclusion violations; deterministic output; nine variation types. Provenance counts: 36 catalog-rule, 34 observed-relationship, 6 stated-requirement, 4 exploratory. Median/max candidate payload 16,526/19,967 bytes; median latency 24.49 ms; median setup plus verification 2 units. Six negative cases passed. See [evaluation report](../../evaluation/invariants/report.json) and [method](../../evaluation/invariants/README.md).
- Commits — `40a8a2c372e316fa56d4f2b6f127aee2f3401390` (initial implementation and evaluation); `d638b805b6b0524ca820987801fb1ae3180e9f38` and `7ad17bf88e647a57fccf2f1baf34accc8740ab0a` (documentation); `286190bef43ba25f2dbd78d403fe7b5e7426e50c` (review fixes); `d5aaded4a9ac16e13da006a1459eb8cf1b8dbf7c` (per-target scope defense).
- Pull request — [private PR #19](https://github.com/DouglasScholl/BugAtlas/pull/19). Python quality [47732375940](https://github.com/DouglasScholl/BugAtlas/actions/runs/47732375940), Windows/Linux/macOS distribution smoke [47732375890](https://github.com/DouglasScholl/BugAtlas/actions/runs/47732375890), and both template checks [47732375886](https://github.com/DouglasScholl/BugAtlas/actions/runs/47732375886) passed on head `1980127`. A scoped-title correction made template evidence pass. An automated review on `d638b80` found three issues, fixed in `286190b`; all three threads are resolved. There is no independent human review submission.
- Open — obtain independent human review. Do not proceed to Phase 09.4.6.4 or merge without the required review.

## TASK-017 — Simplified MCP exploration workflow

- Date — 2026-12-07.
- Base — verified private `origin/main` at `65cd516`, including merged PR #19; current branch `feat/simplified-mcp-exploration-workflow`.
- Changes — additive `start_exploration`, `explore_next`, `record_outcomes`, and `finish_exploration` tools; atomic initial observation creation; transactionally batched outcomes and replay receipts; revision-consistent compact planning; explicit authorization; candidate detail and paged unresolved recovery. See [workflow contract](../SIMPLIFIED_MCP_WORKFLOW.md), [MCP guide](../MCP.md) and [ADR 0016](../decisions/0016-compact-mcp-exploration-orchestration.md).
- Local validation — Linux CPython 3.12.14: 283 tests passed at 87% total coverage. Ruff lint/format, strict Mypy, 574-path case collision validation, template validation, skills and skill fixture validation, package-resource validation, catalog and rule validation, hypothesis and invariant evaluation, retrieval smoke, wheel/sdist validation and outside-checkout smoke all passed. The wheel (352,292 bytes) and sdist (213,839 bytes) passed install, doctor, index, MCP, `uv tool install` and `uvx` checks.
- Scripted workflow evaluation — for eight investigations, high-level vs low-level measured 4/38 MCP calls, 8,743/11,760 request argument bytes, and 18,311/49,427 response content bytes. One local summed call-latency sample was 375/983 ms. The high-level workflow submitted 16 structured observations and eight relationships; low-level tools only exposed eight progressive opportunity-context writes, so this exact data detail limitation is documented. [Machine-readable results](../../evaluation/mcp-workflow-phase-09-4-6-4.json).
- Recovery scenario — 12 MCP calls with 3 deliberate rejections; 6,864 request argument bytes and 16,324 response content bytes. Default shortlist 3,124 bytes; detail 2,714 bytes, against the historical 16,526-byte planner median. No tokenizer or autonomous-agent behavior was measured.
- Hosted checks — private [PR #20](https://github.com/DouglasScholl/BugAtlas/pull/20) passed Python 3.12/3.13/3.14 [run 47798662387](https://github.com/DouglasScholl/BugAtlas/actions/runs/47798662387), Windows/Linux/macOS distributions [run 47798662407](https://github.com/DouglasScholl/BugAtlas/actions/runs/47798662407), and template checks [run 47798662411](https://github.com/DouglasScholl/BugAtlas/actions/runs/47798662411) on head `56abfd7`.
- Open — PR #20 is pushed, open and unmerged. It has one automated Codex review and no independent human review. Wait for independent review before merging; keep the repository private, do not access Almost Works, and do not proceed to Phase 09.4.6.5.

## TASK-018 — Phase 09.4.6.5 implementation checkpoint

- Date — 2026-12-07.
- Base — `origin/main` verified at `cf7c1d95471fa706f810bdf7ab14a955a59c8c21`; feature branch `feat/adaptive-planning-and-coverage`.
- Implementation — outcome-aware adaptive ranking composes the existing candidate planner. Persisted investigation records carry candidate lineage, planned variation IDs/kinds/dimensions and cited relationship IDs. Coverage preserves existing fields and adds independent dimensions, per-kind/per-input-dimension variation counts and unknown targets. No public MCP tool was added.
- Local verification — CPython 3.12.14: 290 tests passed at 88% total statement coverage; adaptive ranker coverage is 82%. Ruff check/format and strict Mypy passed. Skills (6), skill scenarios (33/11 dimensions), rules (32), catalog (100 patterns/25 heuristics), hypothesis smoke, invariant evaluation, template validation, and case-collision scan (584 tracked paths) passed. Wheel (358,707 bytes), sdist (219,921 bytes), and resource synchronization passed. Outside-checkout smoke passed for install, index, doctor, MCP startup, `uv tool install` and `uvx` on both archives; code/resources occupied 849,974 bytes after install.
- Fictional evaluation — in both disjoint eight-case splits, static/adaptive repeated-completed recommendation counts were 8/0 and budget violations 0. Development/held-out median serialized bytes were 5,510/4,100 and 5,516/3,082. Latest local adaptive ranking medians were 0.066/0.051 ms. These are structural offline measures, not defect-discovery evidence.
- Review fixes — preserve detail retrieval for registered adaptive follow-ups and exclude not-applicable opportunities from the entity/operation numerator. Regressions cover both; the workflow scenario is now 19 MCP calls.
- Hosted PR — private [PR #21](https://github.com/DouglasScholl/BugAtlas/pull/21), final implementation head `9bf097f`, passed Python 3.12/3.13/3.14 [run 47811232601](https://github.com/DouglasScholl/BugAtlas/actions/runs/47811232601), Windows/Linux/macOS distribution [run 47811232759](https://github.com/DouglasScholl/BugAtlas/actions/runs/47811232759), and both template checks [run 47811232576](https://github.com/DouglasScholl/BugAtlas/actions/runs/47811232576). Automated P1/P2 findings were fixed and both threads resolved. Independent human review remains pending; keep the PR unmerged until independent review permits integration.
- Next action — obtain independent human review; do not proceed to Phase 09.4.6.6.

## TASK-020 — Integration validation

- Date — 2026-12-07.
- Base — fetched `origin/main` and verified PR #22 merge `420ef52f2b6a490ac1ec3611c07e02c327e3f238`; branch `test/adaptive-exploration-integration`.
- Added test — `tests/integration/test_exploration_workflow_stdio.py::test_fictional_cross_domain_lifecycles_persist_zero_defect_results` runs the official Python SDK over child-process STDIO and six independent fictional application scopes. It checks contracts, adaptive non-repetition, batch outcomes, zero-finding final reports and direct SQLite rows after shutdown.
- Focused result — 1 test passed. The six sessions made 30 calls total, recorded 24 passed investigations, 12 observation rows and six relationship rows, and persisted zero findings. Request and response payloads totaled 18,646 and 134,070 UTF-8 JSON bytes. One local run summed 2,804 ms tool latency. No browser, tokenizer or model was used.
- Full result — 302 tests passed in 112.48 seconds on Linux CPython 3.12.14. Overall statement coverage is 88%; `adaptive_planning.py` is now 100% covered (107 statements), up from 82%, with targeted cases for stale/complete work, variation exhaustion, persisted follow-up recovery, budget rejection and oracle strategy. The overall percentage did not change.
- Local gates — Ruff check and format, strict Mypy (34 source files), template, 596-path collision, package-resource sync, release metadata, catalog (100 patterns/25 heuristics), rules (32), six skills, knowledge validation, doctor, source `uv sync --locked`, MCP smoke, session recovery, adaptive ranking, hypothesis, retrieval, invariant and intelligence evaluations passed. Doctor used isolated writable `/tmp` directories and verified index and session schema 3.
- Efficiency — the 19-call recovery run serialized 7,908 request and 64,037 response bytes and took 1,493 ms summed local tool latency; it rejected three invalid requests, registered three candidates and read three candidate details. The 8-investigation compact comparison measured 4 high-level versus 38 lower-level calls, 8,743/11,760 request bytes, 21,946/52,197 response bytes and 495/1,029 ms summed latency. See [integration report](../INTEGRATION_VALIDATION.md).
- Packaging — wheel and sdist archive validation passed at 367,754 and 225,410 bytes. Outside-checkout smoke passed for both: 868,894 bytes of installed code/resources, index build (1.092s / 1.138s), first MCP startup (1.828s / 1.673s), warm startup (1.787s / 1.658s), doctor (1.525s / 1.509s), plus `uv tool install` and `uvx`. Source checkout `uv sync --locked` and disposable generic skill install/reinstall passed.
- Hosted validation — final PR head `fa9d538` passed Python 3.12/3.13/3.14, Windows/Linux/macOS distribution smoke and both template checks in runs `47828668292`, `47828668264`, `47828668246` and `47828728931`. The first evidence run failed on the unscoped PR title; the title was corrected before the final passing run.
- Status — no verified product-code defect was found, so no runtime code changed. PR #23 merged into `main` at `732afea33abf9b6b4a578e01b429e317295b2271`. GitHub shows successful checks, no submitted review and an empty review decision; independent human review remains a governance follow-up.
- Pilot — not started. Browser visibility cause remains unresolved. No Phase 09.4.7 work started.

## TASK-021 — Benchmark protocol and contracts

- Date — 2026-12-07.
- Base — fetched `origin/main` and verified PR #23 merge at `732afea33abf9b6b4a578e01b429e317295b2271`; branch `feat/benchmark-protocol-and-contracts`.
- Scope boundary — protocol and contracts only. No autonomous agent trials, no runtime or Agent Skills changes, no Phase 09.5-P2, and no access to Almost Works source, challenge definitions, solutions or ground truth.
- Design — randomized order per matched block, five preliminary executions per arm, 120 browser calls including rejected calls, identical tasks and conditions, fresh isolated sessions, synthetic state-change authorization, explicit invalid/incomplete/missing telemetry handling, and a separate third pilot.
- Architecture — draft JSON Schema 2020-12 contracts plus a small Python cross-record validator using the existing `jsonschema` dev dependency. Records cover benchmark, environment, arms, manifests, raw reports, investigations, evidence, submitted findings, evaluator truth, adjudication, validated results and aggregates.
- Fictional example — three arms in one synthetic matched block; arm A reports zero findings, B retains an inconclusive and a confirmed novel finding with unavailable token telemetry/no MCP metadata, and C has one confirmed known defect plus a duplicate symptom.
- Validation — Linux CPython 3.12.14: full suite 316 passed in 114.32s at 88% package coverage; focused benchmark contract suite 14 passed. Ruff check/format, strict Mypy for `src` and `benchmark/validate.py`, template validation, 599-path case-collision scan, six-skill and behavioral-fixture validators, catalog (100 patterns/25 heuristics), rules (32), JSON Schema/fixture validation and offline hypothesis smoke (7 of 44 fictional fixtures) passed.
- Review boundary — five executions per arm are only a preliminary descriptive proposal. Remaining risks include low sample size, model nondeterminism, incomplete frozen truth, reviewer unblinding, novel finding grouping, reset fidelity, unequal total tool effort and inconsistent token telemetry.
- Delivery — commit `365aad36e958558af9630e22f33cc6a7810e1cb7` is pushed; private [PR #24](https://github.com/DouglasScholl/BugAtlas/pull/24) is open. Template and PR-evidence checks passed on its initial head; remaining checks are running.
- Next action — monitor hosted checks and independent review. Keep PR #24 unmerged if required checks or independent approval are absent. Do not run any agent trials or proceed to Phase 09.5-P2.

## TASK-022 — Benchmark evaluator

- Date — 2026-12-07.
- Base — fetched `origin/main` and verified PR #24 merge at `baec87f7a9306640a36a6de4ac8e8d285c69e786`; branch `feat/benchmark-evaluator`.
- Scope — local collection/evaluation only with fictional records. No runtime, Agent Skills or MCP changes. No Almost Works inspection, agent trial, official benchmark or Phase 09.5-P3.
- Architecture — existing `validate.py` now permits an explicitly partial matched block for independent local run evaluation while retaining strict A/B/C validation by default. Added v1.1 result and reviewer-ledger schemas, a local CLI, deterministic run calculation and independent reviewer records. `validate_bundle` remains the cross-record validator.
- Manual fictional checks — A: 0 confirmed and 0/6 calls gives measured defect rate 0. B: one novel confirmation, one inconclusive claim, precision 1/1, 1.5 mean evidence score and 100/9 ≈ 11.11 defects per 100 browser calls. C: one known match, one duplicate among two submitted findings (rate 0.5), recall 1/1, 12.5 defects per 100 browser calls, 12 BugAtlas calls, 8 browser calls and 4,120 measured tokens.
- Focused validation — 36 benchmark contract/evaluator tests passed after three automated review fixes. Full suite: 338 passed in 115.59s on Linux CPython 3.12.14 at 88% package coverage. Ruff check/format, strict Mypy for `src benchmark`, template validation, 609-path collision scan, package-resource sync, six-skill and evaluation validation, catalog/rule validation, benchmark bundle/reviewer checks and the 7-case offline hypothesis smoke passed. `actionlint` was unavailable because it is not installed.
- Environment note — `uv run --locked` could not acquire its lock because `/home/agent/.cache/uv` is read-only. Equivalent focused checks ran directly from the already-present `.venv` executables.
- Integrity/access — intake SHA-256 manifest plus verify-store; evaluation digests cover run manifest, raw report, findings, evidence, investigation records, adjudications, reviewer ledger and ground truth. Directory separation and mode bits are logical local boundaries only. Blinding remains imperfect, and reviewer limitations are mandatory.
- CLI round trip — local temporary-store pass through `prepare-review`, `map-reviews`, `validate-adjudications`, `evaluate`, `collect` and `verify-store`. Synthetic run C result: one known defect, one duplicate / two reports, 8 browser calls, 12 BugAtlas calls, 4,120 tokens, 12.5 defects per 100 browser calls.
- Review fixes — reviewer packets now include opaque evidence IDs, `export-result` deterministically recalculates results before writing, and investigation records are included in the v1.1 input digest contract. Regression tests cover each finding.
- Delivery — implementation commit `6188365b87944ba1896870d6f58854d21fe0b771`, review-fix commit `e360c1d`, and documentation commits are pushed; private [PR #25](https://github.com/DouglasScholl/BugAtlas/pull/25) is open. The PR-evidence workflow initially failed because the description did not use the required template; the corrected description passes. On review-fix head `601cc47`, hosted [Python quality](https://github.com/DouglasScholl/BugAtlas/actions/runs/47851757851), [Python distributions](https://github.com/DouglasScholl/BugAtlas/actions/runs/47851757888) and [template validation](https://github.com/DouglasScholl/BugAtlas/actions/runs/47851757998) all passed. No independent human review is recorded.
- Next action — monitor hosted checks and obtain independent human review. Keep PR #25 unmerged until required checks pass and independent review is complete. Keep formal runs and Phase 09.5-P3 out of scope.

## TASK-019 — Agent Skills Refactoring

- Date — 2026-12-07.
- Base and branch — verified `origin/main` at `04c2529`; `refactor/observation-driven-agent-skills`.
- Changes — six concise skill entry points and 20 progressive references; the four-tool high-level workflow is primary. Skill responsibilities, structured observation batches, candidate review, meaningful variation, adaptation, synthetic authorization, browser/effort/admin budget separation, evidence classification and independent coverage are documented. Six fictional evaluation scenarios were added; source and packaged skills and fixtures are synchronized. Browser visibility cause remains unresolved.
- Local validation — Linux CPython 3.12.14: 290 tests passed, 88% total coverage. Ruff lint/format, strict Mypy, skills/evaluation, catalog/rules, template, 596-path collision and package-resource checks passed. Hypothesis, retrieval, intelligence, invariant and adaptive offline evaluations passed. Linux wheel/sdist archives validated (367,754/225,410 bytes); outside-checkout smoke passed, including MCP startup, skill install/uninstall, CLI, `uv tool install` and `uvx`.
- Behavioral status — 39 scenarios and 11 rubric dimensions; 113 applicable scenario/arm rows remain `not_evaluated`, and four knowledge-assisted rows are `not_applicable`. No autonomous agent trials were run.
- Platform and hosting — private [PR #22](https://github.com/DouglasScholl/BugAtlas/pull/22) at head `fb9b86d` passes Python 3.12/3.13/3.14, Linux/Windows/macOS distribution, and template/evidence checks. Automated contract review was fixed and answered. No independent human review yet.
- Next action — obtain independent human review. Do not merge without required checks and independent review. Do not proceed to Phase 09.4.6.7.

## TASK-023 — Analytics and reporting

- Date — 2026-12-07.
- Base — `feat/benchmark-analytics-reporting` at verified `origin/main` merge `bb101f8103438505634ede24e89ec81d90b19695`.
- Implementation — standalone deterministic analytics module; strict versioned analytics report schema; v1.2 per-run contract adds benchmark/environment/arm-configuration digests; CLI aggregate, compare, report and CSV export; HTML uses inline static SVG and escaped values.
- Synthetic design — five matched blocks across A/B/C from fictional records, with verified expected execution-time pairs, repeated novel identity, zero values, missing telemetry/arm, incomplete/invalid/failed statuses, stale/duplicate/replacement inputs, compatibility, formula escaping and restricted-data checks.
- Validation — CPython 3.12.14: 348 tests passed through the CI-style `.venv/bin/pytest` executable (88% repository package coverage); focused analytics cases include five fictional matched blocks, zero-pair CSV and partial-cohort HTML, plus JSON/CSV/Markdown/HTML. Ruff check/format, strict Mypy, fictional bundle/adjudication validators and repository template validation passed. `git diff --check` passed. The initial hosted Python matrix failed collection because pytest importlib mode omitted the root; `pythonpath = ["."]` resolves it. Automated review fixes corrected empty-comparison CSV columns and missing-arm HTML rendering.
- Delivery — implementation, pytest path and automated-review fixes are on private [PR #26](https://github.com/DouglasScholl/BugAtlas/pull/26), open against `main`.
- Hosted status — all workflows passed on implementation head `ceacb03`: Python 3.12/3.13/3.14, Linux/Windows/macOS distribution, template and evidence checks. Both automated review threads were fixed and resolved. No independent human review is recorded and no reviewer request is configured; keep integration pending until an authorized independent reviewer approves.
- Next action — monitor hosted checks, address findings and arrange independent review. Keep formal benchmark execution and P4 out of scope.

## TASK-025 — Runtime observability and silent failure detection

- Date — 2026-12-07.
- Base — fetched and verified `origin/main` at `edd26cf` (merged PR #27); clean `feat/runtime-observability` branch at task start.
- Audit — read AGENTS.md, six source skills, Playwright inspection guide, observations/hypothesis/session MCP contracts, catalog, simplified workflow and THIRD_PILOT.md. Existing patterns already cover partial persistence, lost acknowledgment, error-to-empty, retries/recovery, duplicate submission, and async/polling concerns.
- Capability review — live Codex tool discovery exposed no Playwright MCP tools or official server instance. Current official Playwright MCP README documents list and single-request detail tools plus console messages; request details can expose headers/bodies. Documentation does not guarantee structured failed/cancelled/incomplete-event fields. No live server execution was claimed.
- Implementation checkpoint — source skills and shared reference, two resilience patterns and one heuristic, twelve fictional regression scenarios, pilot/benchmark call accounting and equal-capability guidance, and docs are edited. Runtime/session/MCP/evaluator schema change is not intended.
- Validation — Linux CPython 3.12.14: 362 tests passed at 88% coverage; Ruff, formatting, strict Mypy, template, package-resource sync, case-collision scan, catalog/rules/skills/fixtures, five offline evaluations, and wheel/sdist outside-checkout smoke passed. Hosted checks and independent review remain pending. Behavioral evaluations remain `not_evaluated`; pilot and benchmark were not run.
- Delivery — commits `7a426df`, `059c021` and `2ad7276` are on private [PR #28](https://github.com/DouglasScholl/BugAtlas/pull/28). Hosted checks and independent review are pending.
- Next action — monitor CI/review, address any valid findings, and keep the PR unmerged until required checks and independent human review allow. Do not run the pilot or benchmark.

## TASK-028 — Authorization hardening (in progress)

- Base: verified `origin/main` `4926a784396bf70e79a4e34e2b3aa706106ed5a2`; branch `fix/authorization-preservation`.
- Preserve control: pre-correction runtime and SDK revision pins plus the pilot protocol SHA-256 remain recorded in `MCP_CONTRACT_REGRESSION_BASELINE.md`; do not alter `docs/THIRD_PILOT.md`.
- Implemented: additive manifest/digest, explicit conflict/ambiguity enforcement, per-target component discovery without operation expansion, linked-resume digest comparison, legacy protections, checkpoint/export/import preservation, authorization Skill guidance and package sync.
- Review fix: conflict checks now apply on new creation and manifest-bearing imports, while legacy allow/deny overlaps remain readable with denial precedence.
- Validation: full suite 374 passed in 318.53s at 88% package coverage. Ruff, format, strict Mypy, Skills/fixtures/catalog/rules, resource sync, release metadata, template, 640-path collision, wheel/sdist validation and outside-checkout smoke passed. No browser, agent trial, official benchmark or real session database was used.
- Pilot control: `docs/THIRD_PILOT.md` SHA-256 is unchanged at `09fd882c41d317ead85bf6453a3f4d7f2cffd5edc875fd23a10545a46ba4b1c4`.
- Delivery: implementation review fix is pushed to private [PR #31](https://github.com/DouglasScholl/BugAtlas/pull/31); automated P1 thread answered and resolved. Hosted checks passed on pre-fix head `6f5d7845a3d3981328afb7aa0dbcef4fce10c4ae`. On `05d98fdec1d92be8393057b9f8cecf8102f02e93`, all hosted jobs failed to start because GitHub reported a billing/spending-limit block. Reruns confirmed the same block. Independent human review remains pending; no reviewer is configured/requested.
- Next: keep unmerged until latest-head hosted checks can run and independent review allows. Stop before Phase 09.4.8.3.

## TASK-029 — MCP contract usability (implementation checkpoint)

- Base — verified `origin/main` PR #31 merge `e78a0114380e9bcb44bad41790a10d1d5118f6bf`; clean branch `fix/mcp-contract-usability` at task start.
- Scope — IMP-029/030 only. Preserve merged IMP-031 authorization guarantees and legacy compatibility. No browser or agent trial, Almost Works inspection, real session database, official benchmark, Inspector/Context Engine implementation, catalog expansion, planner redesign or Phase 09.4.8.4.
- Implementation — start/resume conditional public schema and examples; documented text sanitizer schema rules; safe path/constraint/cross-field diagnostics; candidate lifecycle and eligibility fields; exact oracle source recovery; session-bound full-SHA256 evidence handle helper; updated workflow/MCP/audit/backlog/baseline and synchronized Skills.
- Evidence — tested code/test commit `f3467d96cf0bf77ef49a3b355f912591fb885142`; Linux CPython 3.12.14 full suite passed 376 tests in 289.16s at 88% total coverage (5,347 statements). Ruff lint/format, strict Mypy, Skills, evaluation fixtures, knowledge and rules validators, template validation, wheel/sdist validation, isolated package installation smoke and `git diff --check` passed. Focused official MCP SDK STDIO tests over isolated temporary SQLite also cover minimal start/resume, ID diagnostics, sanitization/redaction, candidate registration/outcomes, oracle recovery and evidence handles.
- Controls — no `docs/THIRD_PILOT.md` edits; omitted/null observations remain accepted and unexplained. Preserve Actions workflows. Hosted CI unavailable under temporary owner policy; do not modify branch protection. Independent review required.
- Scripted fixture results — 24 calls baseline/current, seven intentional negative tests and zero unexpected rejections, three recovery attempts. Request bytes 9,946/10,005; response bytes 66,194/69,437; shortlist 5,657/6,063; detail 3,308/3,336. These counts do not establish agent performance or token savings.
- Delivery — private [PR #32](https://github.com/DouglasScholl/BugAtlas/pull/32) is open; at latest check no hosted checks or reviews were reported. Hosted CI is owner-disabled; Python 3.13/3.14 and Windows/macOS remain unavailable in this local environment. Independent review is pending. No workflow or protection-setting edits.
- Next — obtain independent review, address findings, keep the PR unmerged pending the approved temporary policy, restore hosted CI later, and do not proceed to Phase 09.4.8.4.

## TASK-030 — Exploration lifecycle (implementation checkpoint)

- Base — fetched `origin/main` PR #32 merge `b7ac167102987f230900063556343e832f10d228`; branch `fix/exploration-lifecycle`.
- Scope — IMP-032/034 only. Preserve IMP-029/030/031, Skills Only packaging and all temporary CI/review requirements. No Phase 09.4.8.5.
- Implementation so far — additive checkpoint lifecycle assessment and explicit termination fields; discovery guidance and known-gap uncertainty in the existing recommendation path; up to twelve stable recent observation references in `explore_next`; cross-batch links use existing transaction/session checks; finish requires acknowledgment for known gaps but allows unknown functionality and early completion.
- Regression — full suite passed 384 tests in 311.81s at 87% total coverage on Linux/CPython 3.12.14; focused review regressions passed 4 tests. Temporary SQLite stores cover lifecycle, authorization, cross-batch IDs, restart, revisions and idempotency.
- Validation — Ruff, formatting (251 files), strict Mypy (40 source files), skills (6), skill fixtures (51/11), catalog (102 patterns/26 heuristics), rules (32), template, 7-case hypothesis smoke, distribution build/validation, and isolated wheel/sdist installs passed. Artifacts: wheel 393,218 bytes; sdist 247,570 bytes. `uv tool install`, `uvx`, MCP startup, indexing and doctor passed for both. Skill source/package comparison and `git diff --check` passed. The third-pilot protocol hash is unchanged.
- Scripted results — zero registered opportunities with authorized scope changes from generic `stop` to `discover`/`further_authorized_discovery`; equivalent decision-path MCP calls remain 3, checkpoint response changes from 2,502 to 4,176 bytes, and acknowledged early finish takes 5 calls/18,043 bytes while preserving one known gap. See [evaluation](../EXPLORATION_LIFECYCLE_EVALUATION.md); not real-agent performance.
- Unavailable checks — owner-disabled hosted Actions; no hosted Python 3.13/3.14 or Windows/macOS runs. No browser, autonomous-agent trial, official benchmark or prohibited data access. Workflow and protection settings unchanged.
- Review follow-up — four automated review findings for effective authorization, exhausted budgets, contextual notes, and inactive sessions were fixed and locally validated in `1d6fbae4d3746a996d6b173637f05cefde2c4212` and `9997e684f67be5c8ba8b0f8a1291079f0009c481`. Updated PR-head review remains to be checked after push.
- Delivery — source/test commits `9254e0b608cd4f4aec4b800e05614a5dfd69bbbf`, `1d6fbae4d3746a996d6b173637f05cefde2c4212`, and `9997e684f67be5c8ba8b0f8a1291079f0009c481` are pushed to private [PR #33](https://github.com/DouglasScholl/BugAtlas/pull/33), based on `b7ac167102987f230900063556343e832f10d228`. PR is open and unmerged; hosted checks are absent under the owner-disabled policy. Independent human review remains required.
- Next — address review findings and follow the approved temporary review/validation policy. Keep the PR unmerged until permitted. No Phase 09.4.8.5.
## TASK-031 — Lifecycle reason length hotfix (implementation checkpoint)

- Base — fetched `origin/main` and verified PR #33 merge `8528a983c5a48db5e215336e8d79ff8e2de0e23a`; branch `fix/lifecycle-reason-length`.
- Finding — unresolved automated P2 on PR #33: three authorized maximum-length labels produced a 590-character discovery reason for the 500-character `Text` field. Independent local service reproduction raised Pydantic `ValidationError` during recommendation construction.
- Implementation — replace label concatenation with a bounded instructional reason; include full authorized `Target` records in additive `Recommendation.discovery_targets`. Existing uncertainty and known gaps remain separate; target records retain IDs, labels and scope permissions.
- Regression — service tests cover three/four/twelve targets, 100-character Unicode labels, reason boundary, recommendations/checkpoints/reports, gap preservation and unchanged revision/status on reads. Official SDK STDIO coverage uses a temporary SQLite store and checks all twelve targets and report generation.
- Other lifecycle message review — remaining generated reasons use fixed text or bounded single IDs/statuses/labels; no second concatenation mechanism targeting `Text` was found.
- Validation — Linux CPython 3.12.14: `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -q` passed 389 tests in 297.84s at 87% coverage (5,453 statements); the final focused regression rerun passed 5 tests. `ruff check .`, `ruff format --check .` (251 files), and strict `mypy src benchmark` (40 source files) passed. Skill validation (6), evaluation fixtures (51 scenarios/11 dimensions), knowledge validation (102 patterns/26 heuristics), rule validation (32), `python3 -I scripts/validate-template.py`, and the seven-case hypothesis smoke passed. `uv build --clear`, distribution validation, and isolated install smoke passed for wheel (393,186 bytes) and sdist (247,534 bytes); MCP startup, doctor, `uv tool install` and `uvx` succeeded for both. `git diff --check` passed.
- Unavailable checks — GitHub Actions is owner-disabled: no hosted validation ran. No hosted Python 3.13/3.14, Windows or macOS checks were available in the Linux CPython 3.12.14 environment. Workflow files are unchanged.
- Delivery and review — commits `e4a9624b1723d528a8bae24bd252cecc37190ca4` and `874c92c3a24d1da13c86250674bafad130f3b9c6` are pushed to private [PR #34](https://github.com/DouglasScholl/BugAtlas/pull/34), open against `main` at head `874c92c3a24d1da13c86250674bafad130f3b9c6`. No review threads or reviews are recorded yet. Independent review remains required; no integration until review policy allows.
- Next — IMP-033 is the active task on its own branch; do not merge until independent review and the approved temporary policy permit.

## TASK-032 — Telemetry and accounting (implementation checkpoint)

- Base and code commits — fetched `origin/main` at verified PR #34 merge `6ee411835dc1b0e92cbeff89a956673e04a24f3f`; initial telemetry code/tests commit `60eb6611ff94257fe08f085dccb05a479349846d`, review fix `16da11de6818a511dca96cfbe29cfe0a9d7dccca`, branch `feat/exploration-telemetry`.
- Scope — Phase 09.4.8.5 / IMP-033 only. No browser/agent trial, Almost Works inspection, real session database, official benchmark, new external service, direct Playwright integration, Inspector UI, Context Engine or Obsidian work. Frozen benchmark and pilot records remain unchanged.
- Implementation — metadata-only bounded SQLite event store at MCP dispatch, safe error categories and durations, nullable session attribution, size availability, explicit host/agent reports, best-effort degraded telemetry, separate read-only event/service API and compact checkpoint/report summaries. Historical interaction counters, auth manifests, revisions and session export/import schema are preserved. Details: [telemetry](../TELEMETRY.md), [ADR 0025](../decisions/0025-local-provenance-aware-telemetry.md).
- Regression — official MCP SDK STDIO integration with temporary SQLite covers success/rejection, pre-session validation, domain/revision failures, attributed/unattributed calls, retry/replay, multiple sessions/restart, host/agent reports, zero versus missing, sensitive data exclusion, retention, compatibility, telemetry failure and unchanged exploration/authorization state. The PR P2 regression now checks failed event inserts, unavailable summaries, durable loss markers after recovery/restart, in-memory fallback for marker failure and legacy schema migration.
- Full suite after review fix — `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked pytest -q`: 401 passed in 304.57 s on Linux CPython 3.12.14; 87% total coverage (5,779 statements). `src/bugatlas/telemetry.py`: 82% statement coverage.
- Static checks — `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked ruff check .` passed; `UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked mypy src benchmark` passed with no issues (41 source files). Whole-repository `ruff format --check .` reports only unchanged baseline formatting in `tests/integration/test_session_stdio_regression.py:480`, identical on `origin/main`; all six changed Python files pass the scoped formatter check. `git diff --check` passed.
- Validators/build — skills (6), skill evaluation (51 scenarios / 11 dimensions), knowledge (102 patterns / 26 heuristics), rules (32), package resources, release metadata `0.1.0.dev0`, template, seven-case hypothesis smoke and 646-path collision scan passed. Wheel `398,794` bytes and sdist `252,782` bytes built and validated. Isolated wheel/sdist installation smoke passed for doctor, index, MCP startup, `uv tool install` and `uvx`.
- Measurements — equivalent fictional workload, event accuracy, payload, storage and latency observations are tabulated in [telemetry efficiency measurements](../TELEMETRY.md#efficiency-measurements). Local timings are noisy samples and do not establish causal overhead. No agent performance or token savings claim.
- Platform — GitHub Actions remains owner-disabled; no hosted Python 3.13/3.14, Windows or macOS checks ran. Workflows and protection settings were not changed. Independent review is pending. The repository remains private.
- Review and delivery — automated P2 on PR #35 was fixed in `16da11de6818a511dca96cfbe29cfe0a9d7dccca`; the inline thread is resolved. Private [PR #35](https://github.com/DouglasScholl/BugAtlas/pull/35) is open. No independent human review or hosted status checks are recorded; Actions remains owner-disabled.
- Next — address findings if submitted and obtain independent human review. Keep the PR open and unmerged until the approved temporary validation and review policy permits. Do not proceed to Phase 09.4.8.6.

## TASK-033 — Post-pilot integrated validation checkpoint

- Date — 2026-12-08.
- Base — fetched `origin/main` at verified PR #35 merge `fc4edae8c7ea04bd0f9208d4cd6ba23dad823b13`; telemetry fix `16da11de6818a511dca96cfbe29cfe0a9d7dccca` is an ancestor. Branch `test/post-pilot-integration-validation`.
- Scope — official SDK real-STDIO validation with fictional domains and temporary SQLite; contract and telemetry regression; six Skills, package and local quality gates; validation report and separate pilot runbook. No browser, agent, benchmark, real session database or Almost Works inspection.
- Results — full suite 401 passed in 313.88 s at 87% coverage (5,779 statements); focused workflow/contract/telemetry tests 19 passed. Full command list, cross-domain and measurement records are in [POST_PILOT_VALIDATION.md](../POST_PILOT_VALIDATION.md).
- Scripted measurements — 24 calls, 7 intentional negative/rejected calls, 0 unexpected rejects, 3 recovery attempts, 4 supplemental low-level calls, 10,005 request bytes and 79,030 response bytes. Eight investigations: 4 high-level calls vs 38 low-level. Six fictional domains: 30 calls and 24 outcomes. No browser calls. These are fixture measurements only.
- Compatibility — all six Skills and packaged resources validate; 51 skill fixtures, catalog/rules, wheel/sdist, outside-checkout clean install, doctor, MCP STDIO, `uv tool install`, `uvx` and forced reinstall smoke pass. Hosted/platform limits and exact commands are reported in the validation report.
- Frozen records — `docs/THIRD_PILOT.md` SHA-256 remained `09fd882c41d317ead85bf6453a3f4d7f2cffd5edc875fd23a10545a46ba4b1c4`. No browser/autonomous-agent trial or official benchmark.
- Formatting — pre-existing base mismatch at `tests/integration/test_session_stdio_regression.py:480` was confirmed formatting-only and fixed in separate commit `7c26b95`.
- Readiness — NO-GO pending independent review, hosted/platform checks, live pilot host schema/version verification and approved isolated target. Original omitted/null observations report remains unresolved; no cause inferred.
- Delivery — commits `7c26b95` and `a5e8e4c6910e2f31c62e4106774548fb174bf156` are pushed to private [PR #36](https://github.com/DouglasScholl/BugAtlas/pull/36). The PR is open and unmerged; no reviews, inline threads or commit statuses are recorded yet.
- Next — obtain independent review and address findings; keep Actions policy unchanged. Do not start the pilot, equivalent control, official benchmark or Phase 09.4.9.
- Frozen records — `docs/THIRD_PILOT.md` SHA-256 remained `09fd882c41d317ead85bf6453a3f4d7f2cffd5edc875fd23a10545a46ba4b1c4`. No browser/autonomous-agent trial or official benchmark.

## TASK-034 — Pilot 04 technical retrospective checkpoint

- Date/base — 2026-12-09; BugAtlas revision `1c15e34a872c8b7eea1041b5431f9613c142e4e0`.
- Database handling — opened only the specified Pilot 04 `sessions.sqlite3` and `telemetry.sqlite3` via SQLite `mode=ro`; explicitly set `PRAGMA query_only=ON`. No writes, session resume or other target access. `store_state`: truncation flags false, event recording failures 0; 27 retained events and no measurement reports.
- Session result — pilot revision 9/completed; pre-flight revision 2/active. Pilot has 20 observations, 4 relationships, 0 investigations and 0 findings. Persisted condition-bearing context surface was reported out of scope; `target.conditions=[]`, while the target authorizes the matching `filter` operation/component and enables component discovery.
- Telemetry reconciliation — pre-flight events 1–3: 3 accepted, 378 request bytes, 15,954 response bytes. Pilot events 4–27: 24 calls, 13 accepted/11 rejected and 29,146 request bytes; 4 rejected initialization calls unattributed (7,667 request bytes); 20 session-associated calls (13 accepted/7 rejected, 21,479 request bytes, 174,708 accepted response bytes). All 11 rejected response sizes are unavailable (`NULL`). Agent's 63 Playwright calls are separate reported measurement.
- Confirmed analysis — `SessionScope.permits` requires each non-null condition to occur in the target condition allowlist. Empty list is not wildcard; `discover_components` does not extend conditions. High-level final report path fails to attach telemetry summary; event store itself is intact. No `record_outcomes` call or eligible investigation was persisted.
- Uncertainty — client/schema incompatibility remains probable only; historical start and explore-next arguments are not retained. Exact case-to-event mapping is impossible. No hidden ground truth or defect classification was used.
- Artifacts — [retrospective](../PILOT_04_RETROSPECTIVE.md), [IMP backlog](../IMPROVEMENTS.md#phase-094101--pilot-04-retrospective), [roadmap](../ROADMAP.md#phase-094--pilot-hardening).
- Validation — Windows CPython 3.12.16, `uv 0.13.12`: three existing synthetic regressions passed (`test_explore_next_omitted_and_null_observations_are_accepted`, `test_relationship_requires_valid_evidence_or_explicit_inference`, `test_complete_workflow_survives_restart_and_batch_retry`); no new tests were added. Local relative Markdown links across all seven changed documents passed; `git diff --check` passed. `py -I scripts/validate-template.py` reported checkout-wide CRLF/LF final-newline errors in existing files; new retrospective trailing whitespace was removed. Diff review is limited to seven documentation files. No hosted CI or independent review.
- Delivery/next — open documentation-only PR on `docs/TASK-034-pilot-04-retrospective`; verify remote branch/head/diff and keep open for independent review.

## TASK-035 — MCP client-compatible contracts checkpoint

- Date/base — 2026-12-09; fetched `origin/main` `84b4c6b51ed89fa0271d1dbed414ef53f1821878`; branch `feat/imp-035-mcp-client-contracts`.
- Scope — IMP-035 only. No application/pilot data, browser, Playwright, benchmark, additional MCP tool, or work on IMP-036–042.
- Baseline capture — official Python MCP SDK `ClientSession.list_tools`; isolated in-memory MCP endpoint; temporary SQLite removed after capture. Tool schemas measured as UTF-8 compact JSON with fixed separators. Artifacts `evaluation/mcp-contract-schemas/phase-09-4-10-2-before.json` and `phase-09-4-10-2-after.json` preserve all tool metric summaries and actual tool records for the four high-level tools.
- Schema measurements — high-level total 65,536 → 30,976 bytes (−52.7%). Start: 29,845 → 14,116; `allOf` 1 → 0, `if` 2 → 0, `then` 2 → 0, repeated sanitization pattern placements 35 → 7; definitions 11 → 14 and reference depth 5 → 6. `explore_next` 18,501 → 9,900; outcomes 15,555 → 5,314; finish 1,635 → 1,646. Same serializer used for both snapshots.
- Design — selected one flat typed request with mode-specific server checks and mode descriptions/examples; reused named typed `Text`, `Label` and `Term` definitions through `$ref`. Schema no longer encodes mode cross-field rules, so clients can structurally submit contradictory requests; the server rejects them pre-persistence. Existing `{request: ...}` envelope, omitted `mode="start"`, unknown-field rejection and all authorization/security checks remain.
- Regression — full Linux CPython 3.12.14 suite passed: 401 tests in 276.30 s at 87% (5,779 statements). Focused MCP/authorization/session/Skill set passed 109 tests in 50.79 s; after PEP 695 aliases, the new schema and examples checks passed again (2 tests). The real-STDIO checks cover Draft 2020-12 schemas, before/after sizes, missing-start and contradictory-resume rejection before mutation, omitted-mode legacy start, resume/digest, sanitization, unknown fields, explicit exclusions, narrative resolution/conflicts, component discovery, manifests, idempotency and session compatibility.
- Local quality gates — Ruff lint passed; format passed for all 261 files; strict Mypy passed for 41 source files. Six Skills and 51 fixtures/11 dimensions, 102 patterns/26 heuristics, 32 rules, package-resource sync, release metadata, template links, 651-path collision scan, hypothesis smoke, `git diff --check`, wheel/sdist validation, outside-checkout install, MCP/doctor, `uv tool install` and `uvx` passed. Artifacts: wheel 399,738 bytes; sdist 253,675 bytes.
- Real-client verification — Cloud desktop inventory exposed no Codex application; actual tool representation and smoke are pending. SDK success alone is not compatibility proof. Do not claim autonomous initialization reliability.
- Delivery — implementation commit `428b72c6df5ecf58663976e8f5bd59b49df1ef08` is pushed to private draft [PR #38](https://github.com/DouglasScholl/BugAtlas/pull/38), based on `84b4c6b51ed89fa0271d1dbed414ef53f1821878`. No hosted checks or independent review are recorded. Keep the PR unmerged pending independent review and required local/hosted policy.

## TASK-036 — Authorized condition discovery checkpoint

- Date/base — 2026-12-09; fetched `origin/main` at verified IMP-035 merge `f1ffaed` (PR #38); branch `feat/authorized-condition-discovery`.
- Root cause — Pilot 04's functional condition was absent from `Target.conditions`; `conditions=[]` is an empty allowlist, and component discovery did not extend condition authorization. The retrospective confirms this classification path.
- Design — selected explicit per-target `discover_conditions: false` default. It authorizes functional condition variation only under an already authorized target, operation, component (or separately enabled component discovery), and non-excluded surface. Alternatives considered were operator registration for every condition, interpreting empty lists/observations as discovery, and adding separate MCP/database mechanisms. The latter options either change legacy semantics or add unnecessary contract/storage complexity.
- Integrity — exclusions precede discovery; condition discovery cannot add targets, operations, privileges or environments. Discovery policy appears in authorization manifest/digest when true; false is omitted from canonical digest so historical manifests retain their v1.0 digest. Existing stored sessions default to discovery disabled. Observations only provide evidence for an opportunity that existing policy permits. Arbitrary natural-language condition labels are not a semantic security boundary.
- Diagnostics — out-of-scope opportunities carry bounded reason codes for target, component, operation, condition, explicit exclusion, disabled discovery or ambiguity. Rejection text is generic and does not echo sensitive input.
- Scope/files — runtime authorization, planning eligibility, diagnostics, SQLite/session export-import recovery, regression coverage, IMP-035 SDK schema capture and synchronized source/package Skills. No historical pilot database, target app, browser or benchmark was accessed; no spontaneous registration, general planner refactor, telemetry, UI, Context Engine or pilot was added.
- Schema — the same official MCP SDK `tools/list` capture and compact UTF-8 JSON serializer as IMP-035 reports 30,976 → 31,063 bytes across four high-level tools (+87 bytes, +0.28%). `start_exploration` +87; other three unchanged. Total remains 52.6% below pre-IMP-035 65,536 bytes. Snapshot: `evaluation/mcp-contract-schemas/phase-09-4-10-3-after.json`.
- Validation — full Linux CPython 3.12.14 suite passed 408 tests in 279.35 s at 87% coverage. Ruff lint, full format check (262 files), strict Mypy (41 source files), template, skills (6), skill fixtures (51/11 dimensions), knowledge (102/26), rules (32), hypothesis smoke, package-resource sync, 655-path collision scan, wheel/sdist build and validation, isolated distribution smoke, and `git diff --check` passed. Official MCP SDK real STDIO and temporary SQLite regressions cover default-off/enabled/legacy/exclusion/operation/target bounds, actionable discovered conditions without authorization updates, diagnostics and restart/resume integrity.
- Limits/pending — SDK STDIO is not proof of actual Codex-client compatibility. GitHub Actions is owner-disabled; no hosted checks or independent review are claimed. Keep PR open and unmerged pending independent review and repository policy.
- Review fixes — `3968caa` normalizes human-readable observation labels before constructing surfaces and aligns opportunity enumeration with candidate registration for both allowlisted and discovered conditions. The two review threads are resolved. Full suite after fixes: 408 passed in 279.35 s; Ruff, format, Mypy and diff checks pass.
- Delivery — implementation commit `d1aea61ea75172f03a756acdb7ebf8a2af7d19ea` and review-fix commit `3968caa42da89a66d8bafab3731c06f14dceafe5` are pushed to [PR #39](https://github.com/DouglasScholl/BugAtlas/pull/39); no AI co-authorship.

## TASK-037 — `explore_next` contract reliability checkpoint

- Date/base — 2026-12-09; branch `feat/imp-038-explore-next`, based on fetched `origin/main` at verified PR #39 merge `bc8e622`.
- Scope — Phase 09.4.10.4 / IMP-038 only. No historical pilot database, Almost Works application/ground truth, new public tool, IMP-037 workflow, planner redesign, telemetry redesign, or broad response optimization.
- Evidence — historical Pilot 04 request arguments are unavailable, so omitted/null, empty-reference, candidate-detail, revision and request-ID contract defects are synthetic reproductions, not confirmed historical causes. See [retrospective](../PILOT_04_RETROSPECTIVE.md) and [IMP-038 baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094104--imp-038-explore_next-contract-reliability).
- Design — keep typed request and existing four-tool contract. `register_candidates` defaults true for compatibility; false returns suggestions without registration. Calls without observations check any supplied revision before planning. Observation batches require both revision and request ID and defer replay/revision precedence to the session transaction, preserving exact retries. Candidate detail cannot share a request with an observation write or explicit shortlist budget. Evidence-backed relationships require valid same-batch/current-session references; uncited inference requires confidence. Candidate detail distinguishes malformed, unknown, obsolete and unavailable conditions where session state supports that distinction.
- Recovery — observations commit atomically at one revision. If later planning/registration/response work fails, diagnostics name the observation commit revision and latest session revision available, with instructions to continue without observations at the latest revision. Exact batch retries replay before stale revision checks. Forced failure injection and real-STDIO exact replay both verify no duplicate observations. Stale registration requests do not duplicate investigations. The realistic five-call STDIO journey has zero low-level fallbacks.
- Measurements — official MCP SDK schema total 31,063 → 32,053 B (+990 / +3.2%); `explore_next` 9,900 → 10,890 B. No added conditional JSON Schema structures. Equivalent scripted journey: 24 calls, 7 intentional rejects, 0 unexpected rejects, 3 recoveries, 10,005 request bytes and 79,370 → 79,303 response bytes. New fictional recommendation/detail/registration journey: 5 calls, 1 intentional stale-revision rejection, zero unexpected rejects/recoveries/fallbacks, 1,595 request bytes and 15,952 response bytes. Byte measurements do not imply model-token savings.
- Validation — full Linux CPython 3.12.14 suite: 413 passed in 286.04 s at 88% coverage (5,932 statements). A forced post-commit planning failure verifies committed/latest revision reporting and no-duplicate recovery; real-STDIO exact retry verifies replay after the original expected revision is stale. Ruff lint/format, Mypy, all six Skills, 51 evaluation scenarios, 102 patterns/26 heuristics, 32 rules, hypothesis smoke, template validator, wheel/sdist checks, isolated distribution smoke and final `git diff --check` passed. Wheel 405,594 B; sdist 259,576 B.
- Review fixes — two automated PR review findings were addressed: observation batches now reach the session replay ledger before stale-revision checking, and partial-failure guidance reads the latest session revision rather than reusing the observation commit revision.
- Delivery — implementation commit `cbf421f`, review-handoff commit `935a591`, and review-fix commits `db03a41` and `4a6559e` are pushed to private [PR #40](https://github.com/DouglasScholl/BugAtlas/pull/40). PR is open and unmerged; independent human review and hosted checks are pending. GitHub Actions is owner-disabled. Actual Codex client compatibility is not verified.

## TASK-038 — Spontaneous investigation registration checkpoint

- Date/base — 2026-12-09; branch `feat/imp-037-spontaneous-registration`, based on fetched `origin/main` at IMP-038 PR #40 merge `f5aea4b`.
- Scope — Phase 09.4.10.5 / IMP-037 only. No pilot database, Almost Works app/ground truth, browser, benchmark, general planner ranking redesign, telemetry redesign, new public tool, UI, Context Engine, or vault work.
- Design — optional `explore_next.discovery` extends the current four-tool workflow. It uses a manual-source persisted investigation with spontaneous provenance; requires a current authorized surface, saved same-surface observations, and evidence handles already present on those observations. It records expected behavior/source, actual behavior, confidence, uncertainty and reproduction. It starts for validation but creates no outcome or finding. See [ADR 0029](../decisions/0029-spontaneous-investigation-registration.md).
- Test coverage — official MCP SDK STDIO and a temporary SQLite store use fictional parcel data. The journey checks authorized condition discovery, invalid/missing evidence, unauthorized target/component/operation, explicit condition exclusion, revision conflict, retry after client/server restart, two distinct defects on one surface, one confirmed and one inconclusive outcome, and finding presence in the final checkpoint. No low-level fallback occurs.
- Measurements — 13 tool calls: 7 accepted, 6 intentional rejections, 1 recovery, 0 low-level fallback; 9,499 request bytes and 12,245 response bytes. Final published schemas total 33,649 B; `explore_next` is 12,486 B. Full artifact and method: [contract regression baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094105--imp-037-spontaneous-registration). Byte totals do not imply model-token savings.
- Review fixes — merged evidence is rejected before either `record_result` or `record_outcomes` commits if it would exceed eight distinct handles; the session stays readable and the investigation stays in progress. Planner associations now persist as candidate aliases while retaining manual spontaneous provenance. Candidate IDs resolve to the linked investigation for outcomes, details, adaptive history and planning. Bundle validation accepts the exact discovery evidence recorded before a result.
- Validation — Linux CPython 3.12.14: 419 tests passed in 288.65 s at 88% coverage (6,113 statements). Ruff lint/format, Mypy (35 source files), six Skills and 52 scenarios/11 dimensions, 102 patterns/26 heuristics, 32 rules, hypothesis smoke, template, package-resource sync, 661-path collision scan, and full MCP contract regressions passed. On the review-fix head, wheel/sdist built at 410,338/264,345 B; archive validation, isolated installs, MCP/doctor smoke, `uv tool install`, and `uvx` passed. Actual Codex-client compatibility was not verified.
- Delivery — implementation commit `cbc1515` and review-fix commit `9bdd9ab` are pushed to open [PR #41](https://github.com/DouglasScholl/BugAtlas/pull/41); both inline review threads are answered and resolved. GitHub Actions remains owner-disabled; hosted CI and independent human review are not claimed.
- Next action — await independent review and repository policy. Keep the PR unmerged pending review.

## TASK-039 — Actionable and safe MCP diagnostics checkpoint

- 2026-12-14 follow-up in review — [P1](https://github.com/DouglasScholl/BugAtlas/pull/13#discussion_r4811382120), `fix/redact-diagnostic-keys` from `2626ba3`, correction `fc45cb3`. See [TASK-039](TASKS.md) and the PR for evidence. Supervisor integration pending.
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
- Git delivery — local `.git/index.lock` creation failed with read-only filesystem. The files were committed through the GitHub API to remote branch `feat/imp-042-integrated-validation` (initial commit `18bb12b`, followed by full-content and documentation sync commits); [PR #45](https://github.com/DouglasScholl/BugAtlas/pull/45) is open and ready for independent review. The PR tree was rebuilt from the confirmed base and local blob hashes. Local checkout synchronization remains pending. Hosted CI and independent review are not claimed; do not start Pilot 05.
- PR review correction — the initial remote upload truncated long test files, which triggered an automated P1 finding. The complete three integration modules were restored from the local tree and blob hashes were verified; the full 431-test suite and all seven installed-wheel selectors passed. The finding is outdated and its review thread is resolved. A subsequent automated review reported no findings; independent human review remains pending.

## TASK-043 — Independent browser call accounting checkpoint

- Date/base — 2026-12-10; fetched `origin/main` verified at confirmed merge `24df8dd52e86e741c0887e58d303510f3d04176b`; branch `feat/phase-09-4-10-9b-browser-accounting`.
- Scope — independent benchmark-only STDIO proxy; no Pilot 05, real browser target, Codex Desktop session, BugAtlas runtime behavior/dependency, global config or benchmark threshold change.
- Architecture — [ADR 0033](../decisions/0033-independent-browser-mcp-accounting.md): standalone proxy between MCP host and Playwright server; JSONL accounting artifact outside runtime distribution; host-specific telemetry/in-BugAtlas instrumentation rejected as the primary cross-arm counter.
- Work — proxy/reconciler modules, SDK fixture, regression tests, paired synthetic calibration, Windows operator procedure, runbook/readiness/project-state updates. Event records do not include raw IDs, request/response bodies, tool arguments, stderr or browser data.
- Evidence — four independent fixture requests reconcile to exactly four physical invocations (2 success, 1 tool error, 1 configured timeout); 10 paired control/proxy runs preserve schemas/results and each independently reconcile 4 calls. Observed paired median latency delta +87.317 ms; mean +97.387 ms; per-run artifact 2,496 bytes; all 10 paired deltas were positive. These timings include process startup and synthetic local STDIO and are not actual browser performance. Report: [JSON evidence](../evidence/browser-accounting-synthetic-calibration.json).
- Review correction — PR #46 identified asyncio's 64 KiB downstream `readline()` limit. The proxy now frames downstream responses from chunks without the line limit; a regression verifies byte-for-byte forwarding of a 100 KiB JSON-RPC response with no payload persistence.
- Validation — final full suite after the review correction: 446 passed in 475.96 s at 89% coverage; focused proxy subset: 15 passed. Ruff, format, strict Mypy (`src benchmark`) and `git diff --check` passed.
- Open — actual Playwright server compatibility, Windows operator workflow, evaluator-log access boundary and Codex Desktop project config loading are pending. Pilot 05 remains PENDING and formal benchmark NO-GO.
- Delivery — review fix `d7197e1` is pushed to `feat/phase-09-4-10-9b-browser-accounting`; [PR #46](https://github.com/DouglasScholl/BugAtlas/pull/46) remains open against verified `main` base `24df8dd52e86e741c0887e58d303510f3d04176b`. The P1 thread was answered and resolved. Pilot 05 remains pending actual Playwright/Codex Desktop validation.
- Next — obtain independent review and record actual Windows Playwright/Codex Desktop validation; keep Pilot 05 pending.

## TASK-044 — Phase 09.6.5 catalog integration and validation checkpoint

- Date — 2026-12-10.
- Base — fetched `origin/main` and local base `998f034ac79f9e2a6eda797194544dc2c10356d2`; branch `feat/phase-09-6-5-catalog-expansion`.
- Scope — integrate the disclosure-approved generic knowledge hypotheses and validate the complete source/package catalog; do not implement the Phase 09.6.6 applicability gate.
- Changes — 12 new patterns (`INPUT-011`, `DATA-013/014/015/016`, `RULE-011/012`, `STATE-013`, `RECOV-011/012`, `ROLE-007/008`); 15 enrichments across 13 stable IDs. No new heuristics, combination rules, taxonomy terms or public schemas. All new entries remain `needs_human_review`.
- Catalog result — 102→114 patterns, 26 heuristics unchanged, 32 rules unchanged, and 128→140 retrieval entries. Source/package resource sync passed.
- Retrieval result — six fictional contexts; target rank 1 in 3/3 positive cases after contextual feature/category input, 0/3 at baseline; exact-target precision at K=5 20% for this author-labeled sample. Incomplete history context returned `DATA-013` as `potentially_applicable`. Two negative cases produced six new-candidate recommendations with absent prerequisites. See [evaluation report](../KNOWLEDGE_CATALOG_EXPANSION.md).
- Cost sample — SQLite index 413,696→446,464 bytes (+7.9%); one build 28.635→29.354 ms; 180 warm retrieval calls median 5.983→6.772 ms and p95 6.691→7.584 ms. Six compact JSON response sums 20,161→22,088 bytes (+9.6%); these byte counts are not token savings. Local sample is not a formal performance benchmark.
- Validation — Linux CPython 3.12.14: full suite 446 passed in 329.92 s at 89% coverage. Ruff check, format (289 files), strict Mypy (`src`), template, package-resource synchronization, catalog schema/taxonomy/cross-reference/unique-ID validation, statistics, 32-rule validation, seven-case hypothesis smoke and diff checks passed. Wheel/sdist distribution validation and outside-checkout smoke passed (441,356 / 286,284 B); installed doctor, index, MCP/official-SDK and tool-install smokes passed.
- Remaining — independent semantic review and hosted checks are pending. Pilot 05 stays pending; formal comparative benchmark stays NO-GO.
- Delivery — implementation commit `15f1b4c6a0fc7e7ef680f6bb4c3c30748451d84b` is pushed on `feat/phase-09-6-5-catalog-expansion`; open private [PR #47](https://github.com/DouglasScholl/BugAtlas/pull/47). GitHub reports a clean merge state, no review decision and no checks in the current rollup.
- Next — obtain independent human review and required check results; do not merge before those gates.

## TASK-045 — Phase 09.6.6 contextual applicability gate checkpoint

- Date/base — 2026-12-10; PR #47 merged to `main` at `0bb2967cf3381f90fa9125182c7cdeddb10c41b4`; feature branch `feat/TASK-045-contextual-applicability`.
- Scope — separate pattern relevance from prerequisite satisfaction, preserve bounded discovery for unknown capabilities, and retain existing authorization and spontaneous discovery behavior. No catalog expansion, new planner, tool or dependency.
- Decision — [ADR 0034](../decisions/0034-target-scoped-capability-applicability.md) adds open target-scoped capability evidence, reuses feature observations and planner discovery, and gates candidates before actionable selection.
- Changes — optional `required_capabilities` on existing pattern applicability; applicability metadata on the 12 Phase 09.6.5 entries; scoped evidence on retrieval and planning requests and feature observations; target-specific session planning; concise updates to three existing Skills and docs. Multi-target merging retains empty request allowlists and reapplies shared candidate-count and 192 KiB payload bounds with omission reporting. Canonical/package resources are synchronized.
- Baseline/evaluation — exact Phase 09.6.5 serialized inputs were unavailable; reconstructed two negative contexts reproduced three of the documented six retrieval matches. The gate returns all three as incompatible and the planner selects zero as actionable investigations. Positive exact-target recall remained 3/3 at K=10 (rank 1 in 2/3); incomplete history remained rank 1 and conditional. Six contexts, response sizes, local latency and 114/500/1,000-pattern scale are documented in [the evaluation](../CONTEXTUAL_APPLICABILITY.md); serialized sizes are not token counts.
- Validation — full suite before review fixes: 453 passed in 334.03 s at 89% package coverage. Review fixes were followed by 41 passing contextual applicability, observation, exploration STDIO and official-SDK integration tests; Ruff check/format and strict Mypy (`src benchmark`) passed again. The suite includes the updated official-SDK MCP schema-size regression. Template, resource sync, catalog (114 patterns/26 heuristics), 32 rules, six Skills/52 evaluation scenarios passed. Wheel/sdist validation passed (445,660 / 290,182 B); isolated installs from both archives passed doctor, index build, MCP startup, `uv tool install` and `uvx`.
- Boundaries — synthetic results only; no autonomous agents, real apps or defect discovery tested. Pilot 05 remains pending; formal benchmark remains NO-GO; Phase 09.6.7 remains not started.
- Delivery — Conventional Commits `2e42ab7` (implementation), `fec1f28`/`3e1b979` (handoff) and `9eb9578` (review fixes) are pushed to `feat/TASK-045-contextual-applicability`; [PR #48](https://github.com/DouglasScholl/BugAtlas/pull/48) is open against `main`, mergeable, with no hosted status checks reported. Both automated review threads are resolved; independent human review remains pending.
- Next — obtain independent review; do not merge before review. Stop after Phase 09.6.6.

## TASK-046 — Phase 09.6.7 practical readiness checkpoint

- Date/base — 2026-12-10; exact fetched `origin/main` PR #48 merge `8ef76060431eca7e05400f187f1a466b3a8eb3f`; branch `docs/TASK-046-phase-09-6-7`.
- Scope — validate the integrated implementation after review corrections, prepare concise setup/reporting instructions and a future four-run fictional diagnostic, update task/state/roadmap/handoff. No agent trials or runtime feature development.
- Files — [readiness report](../PHASE_09_6_7_READINESS.md), [diagnostic protocol](../../benchmark/PRACTICAL_DIAGNOSTIC.md), task board, project state, roadmap and handoff.
- Install guidance — existing Linux/Windows private-wheel, source checkout, managed six-Skill install/update and Codex MCP procedures reviewed. Linux environment uses CPython 3.12.14; Windows and real Codex Desktop remain operator checks.
- Validation — Linux CPython 3.12.14: `uv sync --locked --cache-dir /workspace/.bugatlas-uv-cache` passed; full suite 453 passed in 333.13 s at 89%. Catalog (114/26), 32 rules, six Skills/52 scenarios, hypothesis smoke, resources, official MCP SDK STDIO 1.30.0, Ruff, format (296 files), strict Mypy (47 files), template, 724-path collision scan, wheel/sdist build/archive validation and outside-checkout smokes passed. Wheel/sdist sizes 445,856 / 290,362 B. Isolated uv tool install/reinstall, doctor with writable paths and six Skill dry-run/install/repeat-install passed. `gh run list --commit 8ef7606...` returned no hosted runs. Windows host commands and Codex Desktop were not exercised.
- Review follow-up — PR #49 P2 findings are addressed in the readiness and diagnostic docs: commands now match wheel versus checkout installs, each arm has isolated OS/host skill and MCP profiles with visible-inventory preflight, and the report includes distribution build/validation/outside-checkout smoke commands.
- Safeguards — Pilot 05 remains PENDING; formal benchmark stays NO-GO; no evaluator truth or hidden app defects accessed; diagnostic task is separate from the formal benchmark.
- Delivery — Conventional Commits are pushed on `docs/TASK-046-phase-09-6-7`; [PR #49](https://github.com/DouglasScholl/BugAtlas/pull/49) is open. Latest GitHub state is `UNKNOWN` merge state with no hosted checks or review decision reported. `origin/main` remains `8ef76060431eca7e05400f187f1a466b3a8eb3f`.
- Next — await PR review/integration and Windows/Codex Desktop/Playwright operator evidence. Stop at Phase 09.6.7; keep Pilot 05 pending and formal benchmark NO-GO.

## TASK-051 — R3 routine MCP interface checkpoint

- Date/base — 2026-12-11; `main` at `5e5a0f3`; branch `claude/funny-dirac-p44bhe`.
- Resume — read [ROUTINE_MCP_CONTRACT.md](../ROUTINE_MCP_CONTRACT.md), then `src/bugatlas/routine_workflow.py` (tools) and `SessionService.routine_write` (transaction).
- Invariants:
  - the store stays at `user_version` 3;
  - offers live in a separate file;
  - each registered candidate writes `investigation_registered` and `investigation_progressed` activities, so the bundle validator is unchanged;
  - `allowed_pairs` is omitted when it equals the Cartesian product.
- Validation — see the PR for the full-suite, Ruff, mypy, catalog, Skills and packaging results.

## TASK-052 — R4 exploratory intelligence correction

- Date — 2026-12-11.
- Base — `main` at `0b9cd0e` (R3 merged); branch `claude/funny-dirac-p44bhe`.
- State:
  - The value model and the single recommendation path are implemented.
  - The fixtures are labeled. Reserved was evaluated after the model was frozen and re-run once after the review correctness fixes.
- Resume — read [ADR 0041](../decisions/0041-exploratory-value-model-and-single-recommendation-path.md) and `evaluation/phase-r4/README.md`. To reproduce, rerun `evaluation/phase-r4/harness.py`. Do not retune against `labels/reserved`.

## TASK-053 — R5 Skills consolidation and profile migration

- 2026-12-14 follow-up in review — [P1](https://github.com/DouglasScholl/BugAtlas/pull/12#discussion_r4799663469), `fix/skills-installed-files` from `2626ba3`, correction `4444206`. See [TASK-053](TASKS.md) and the PR for evidence. Supervisor integration pending.
- Date — 2026-12-12.
- Base — `main` at `e69fbd8`; branch `orchestrator/r5-skills-migration/root`.
- State:
  - Skills, migration, tests, measurements and docs are implemented.
  - Default stays `legacy`.
- Resume — read [ADR 0042](../decisions/0042-methodology-skill-and-routine-adapter.md) and `evaluation/phase-r5/README.md`. Reproduce with `evaluation/phase-r5/budgets.py`; limits and results are in [CONTEXT_BUDGETS](../CONTEXT_BUDGETS.md).

## TASK-054 — R6 integrated validation checkpoint

- Date — 2026-12-12.
- Base — `main` at `fe1e6b5`; branch `orchestrator/r6-validation/root`.
- State — integrated by PR #59 (`069ed10`); default stays `legacy`; ADR 0042 item 4 blocked, not passed (see TASK-054 and draft PR #60); R6 not complete; R7 suspended.
- Resume — read [ADR 0043](../decisions/0043-r6-validation-and-default-profile-hold.md) and `evaluation/phase-r6/README.md`; rerun `validate_r6.py` and `host_probe_codex.py` as described there.

### Rollback follow-up on 2026-12-14

- `fix/r6-legacy-rollback` from `05e36b0`, change `b494161`. [PR #59 review](https://github.com/DouglasScholl/BugAtlas/pull/59/files) identified a verification failure when rolling back to a pre-R3 installation.
- The isolated probe against archived `5e5a0f3` rejected `offer_store` and `tool_profile`. The corrected probe found 26 legacy tools and refused routine. The regression uses a strict legacy configuration. No changes to installed slots or global settings.
- Pending independent review and supervisor integration. This does not satisfy ADR 0042 item 4.

## TASK-058 — Simplification S1 · 2026-12-14

- Verified #66 → `b38b961`, #67 → `5ff7dd5` on main. Synced draft #60 from `7812a21` to `b89dabf` by merge, preserving both project state entries. No diff under `evaluation/phase-r6` against the prior draft. Gate unit tests passed (17). No acceptance run.
- [S1](../decisions/0044-simplification-s1.md) records the temporary SDK probe on main (8,956 B input plus descriptions), the serialized context rejection and the registration predicate inspection. Proposed measurements are targets. No runtime edits.

## TASK-059 — Context version · 2026-12-14

On the #68 tree the CLI checkpoint round trip failed with invalid_session_data.
The shared patch accepts only version 1.0, excludes it from serialization and
requires another field. CLI/MCP round trips in both modes now pass, including
replay without version. See PR evidence for final checks. No routine schema change.

## TASK-060 — Registration capacity · 2026-12-14

At 100 with no declared limit the pre-fix fallback returned investigate and routine
offered reproduction of a suspected defect. Regressions exercise 99/100 with
absent, 50, 100 and 150 budgets, two writers competing for one slot, closure at
capacity, and atomic rejection of a candidate plus discovery at 99. See the
[handoff](HANDOFF.md#task-060--registration-capacity) for S3/S4 boundaries.

## TASK-061 — Routine-3 · 2026-12-14

Base `60a453e`. Before product edits, froze fictional pairs in
[evaluation/phase-s3](../../evaluation/phase-s3/fixtures_s3.py). The R5 recorder
measured v2 across 30 starts through a first evidenced outcome (median 2,707 B
in four calls including catalog). Original R5 stress remains 9 calls and 19,287 B.
Full baseline started before these edits. Record the result separately.

Baseline completed with 735 passing tests, 86% coverage. S3 adds an isolated
adapter and reuses session and recommendation logic. Preliminary review of
`7cacace` found offer database replacement during index rebuild, a removable
profile marker and overly permissive term normalization. Fixed in `5c526d0`
with regressions. Ten targeted tests and 155 R5 checks passed. See
[S3 evidence](../../evaluation/phase-s3/README.md) for paired numbers,
stress exceptions and provenance. Record final-head validation in the PR.

GitHub review on `b155bc5` identified inaccessible v3 CLI report/export.
Reproduced `invalid_store` with an explicit store, enabled those two existing
readers for that case and corrected v3 finish guidance. Eleven targeted tests
passed including refusal of CLI import. Updated the measured finish response.

## TASK-062 · S4 runtime

Reproduced S3 JSON on 971a4d1. The v3 compact repeat replays the expanded
plan. Focused reads retain global vetoes. The 30 scripted journeys reached
1,953.5 B median. The seven-page stress remains outside average budgets.
[Evidence and remaining work](../../evaluation/phase-s4/README.md).

## TASK-063 · S4 managed activation

Tested the shared adapter, wrong handshake, user edits, v2/v3 isolation,
resume after restart, a fictional blocked outcome and persistent gaps. The
stored observation carries a session-scoped evidence handle. Profile switches
use temporary installation fixtures. Exact head checks belong in the PR.

## TASK-068 — Product recovery

- Base `6641ca0`; branch `claude/funny-cori-lmlwwp`. Stage 1 commit `72ba919` (tolerant
  inputs, vetoes, relations, outcomes); stage 2 adds domain knowledge, context, redundancy,
  budgets, docs. Before/after JSON in `evaluation/product-recovery/`.
- Integration — `DONE`. PR #79 merged as `51d1ac1` (head `9380c8e`); independent review without reproducible blockers; Codex P1/P2 fixed. Pending: real routine-3 pilot. R6 not approved, R7 not concluded.

## TASK-069 — Exploratory intelligence

- Base `1099e5d`; branch `claude/eloquent-lovelace-3gwajl`. Stage 1: contract, evidence quality, memory, domains, planner. Stage 2: evaluation, tests, docs. Resume from Git; before/after JSON in `evaluation/exploratory-intelligence/`.
- Integration — `PENDING`. No merge, no approval recorded.

## TASK-073 — Exploration recovery

- Base `a44df0b`, branch `fix/073-exploration-recovery`. Commits `8246a32` and `6f9b09a` cover the contract and planner. See [evaluation](../../evaluation/recovery/README.md).
- Linux Python 3.12. Unit and end-to-end block passed 492 tests after clarifying the audit fixture. Integration block passed 457 tests with one reference budget violation. Shortened both reference copies and reran the failing test successfully. Seven additional relevance tests passed. Validation used separate runs.
- A synthetic STDIO replay preserved the revision and returned replayed=true. Conversion tests cover 68 relation declarations. End-to-end coverage samples representative relations. No authenticated pilot or rollout.
- PR #87 review follow-up from `0b09f13` — reproduced one stale rejection after a corrected observation ID. Matched stable cases and valid readings separately from payload idempotency. The new STDIO control failed before the fix and passed afterward, including changed title, summary, combined corrections and independent controls. A split retry cannot consume a sibling on receipt replay after restart.
- Local verification — 29 focused integration tests across recovery, post-diagnosis, routine skills, STDIO and context budget passed. Five additional review, restart and repetition tests passed. Legacy digest smoke check, Ruff, mypy, skill validation, resource synchronization and template validation passed. Awaiting review on the updated branch.

## TASK-074 — Where to investigate

- Base `a136e3f`, branch `claude/gallant-bohr-9dvrgy`. Fixtures and evaluator criteria frozen in `cb4649d` before the reserved cases ran. See [evaluation](../../evaluation/area-planning/README.md) and [ADR 0051](../decisions/0051-area-choice-before-the-plan.md).
- Linux Python 3.12, fictional data, temporary stores only. No appliance, pilot, private Vault or third-party installation was touched.
- Unit suite 525 passed. Integration block (recovery, relevance, routine-3, relational, unanchored, transversal, post-diagnosis, diagnostics, contextual) 123 passed with one reference-budget violation; the adapter reference was shortened to 7,964 B (limit 8,000 B unchanged) and the budget, skill-contract, installation-profile and survey STDIO tests then passed (49). New tests: area planning (14), coverage memory (9), domain inference support (7), semantic coverage STDIO (5), area survey STDIO (5), opt-in budget (1).
- Before/after on the baseline worktree: domain inference 2 failures → 0, semantic coverage 3 → 0, `also_targets`/multi-step/read-only 3 → 0. Area choice: top-1 relevant 4/10 → 10/10, calls 26 → 13. First reserved run padded options with basic checks; fixed and both runs kept.
- Ruff, format, strict mypy, template, resources, knowledge, rules, skills and `evaluate-recovery.py` passed; catalog fingerprint unchanged.
- Post-merge — PR #88 merged at `fcc7c1b` by the maintainer. Codex findings on `4c795da` (version tie, write-only change path, vetoes over a saved plan) were reproduced by failing unit tests and fixed in `1cd06e8` and `8b42abd`; Codex re-review of `8b42abd` found no issues. Unit area-planning tests 17 passed, survey STDIO 5 passed, evaluation unchanged.
