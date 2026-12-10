Warning: truncated output (original token count: 25120)
Total output lines: 515

# Handoffs

Use the [handoff template](../../templates/HANDOFF.md) to record a transfer. Keep the latest record per task here or link to its canonical location. The successor confirms the reference, next action and ownership on the [task board](TASKS.md).

| Task | Latest handoff | Git reference | Date |
| --- | --- | --- | --- |
| TASK-001 | [Repository bootstrap](#task-001--repository-bootstrap) | `d72f632331b2c9783149d02bd0fa0760b2957a38` | 2026-11-30 |
| TASK-002 | [Knowledge foundation](#task-002--knowledge-foundation) | `fix/knowledge-foundation-remediation` | 2026-11-30 |
| TASK-003 | [Contextual knowledge retrieval](#task-003--contextual-knowledge-retrieval) | `feat/contextual-retrieval-engine` | 2026-11-30 |
| TASK-004 | [MCP STDIO adapter](#task-004--mcp-stdio-adapter) | `feat/mcp-server` | 2026-12-01 |
| TASK-011 | [Pilot session and MCP reliability](#task-011--pilot-session-and-mcp-reliability) | `fix/pilot-session-and-mcp-reliability` | 2026-12-05 |
| TASK-012 | [Exploratory intelligence refinement](#task-012--exploratory-intelligence-refinement) | `645c41fff0f68fc2ec9fd807b8d9a48a74df8ad1` | 2026-12-05 |
| TASK-013 | [Installation, usability and Windows CI](#task-013--installation-usability-and-windows-ci) | `fix/skills-null-manifest-rollback` | 2026-12-06 |
| TASK-014 | [Windows path-collision hotfix](#task-014--windows-path-collision-hotfix) | `fix/windows-path-collision` | 2026-12-06 |
| TASK-008 | [Installation and onboarding documentation](#task-008--installation-and-onboarding-documentation) | `docs/installation-and-onboarding` | 2026-12-04 |
| TASK-009 | [GitHub presentation and visual identity](#task-009--github-presentation-and-visual-identity) | `docs/github-presentation-and-branding` | 2026-12-04 |
| TASK-010 | [Packaging and installation experience](#task-010--packaging-and-installation-experience) | `feat/distribution-and-installation` | 2026-12-04 |
| TASK-042 | [Integrated validation and Pilot 05 readiness](#task-042--integrated-validation-and-pilot-05-readiness) | `72af46b8c95f20356a18b8a0d68234e0156d626a` (workspace changes uncommitted) | 2026-12-09 |
| TASK-015 | [Observation and relationship engine](#task-015--observation-and-relationship-engine) | `feat/observation-relationship-engine` | 2026-12-07 |
| TASK-031 | [Lifecycle reason length hotfix](#task-031--lifecycle-reason-length-hotfix) | `fix/lifecycle-reason-length` | 2026-12-08 |
| TASK-016 | [Invariant and hypothesis engine](#task-016--invariant-and-hypothesis-engine) | `feat/invariant-hypothesis-engine` | 2026-12-07 |
| TASK-017 | [Simplified MCP exploration workflow](#task-017--simplified-mcp-exploration-workflow) | `feat/simplified-mcp-exploration-workflow` | 2026-12-07 |
| TASK-019 | [Agent Skills Refactoring](#task-019--agent-skills-refactoring) | `refactor/observation-driven-agent-skills` | 2026-12-07 |
| TASK-020 | [Integration and validation](#task-020--integration-and-validation) | `test/adaptive-exploration-integration` | 2026-12-07 |
| TASK-021 | [Benchmark protocol and contracts](#task-021--benchmark-protocol-and-contracts) | `feat/benchmark-protocol-and-contracts` | 2026-12-07 |
| TASK-022 | [Benchmark evaluator](#task-022--benchmark-evaluator) | `feat/benchmark-evaluator` | 2026-12-07 |
| TASK-023 | [Analytics and reporting](#task-023--analytics-and-reporting) | `feat/benchmark-analytics-reporting` | 2026-12-07 |
| TASK-024 | [Benchmark integration and validation](#task-024--benchmark-integration-and-validation) | `test/benchmark-integration-validation` | 2026-12-07 |
| TASK-025 | [Runtime observability and silent failure detection](#task-025--runtime-observability-and-silent-failure-detection) | `feat/runtime-observability` | 2026-12-07 |
| TASK-026 | [MCP contract audit](#task-026--mcp-contract-audit) | `docs/mcp-contract-audit` | 2026-12-08 |
| TASK-032 | [Telemetry and accounting](#task-032--telemetry-and-accounting) | `feat/exploration-telemetry` | 2026-12-08 |
| TASK-038 | [Spontaneous investigation registration](#task-038--spontaneous-investigation-registration) | `feat/imp-037-spontaneous-registration` | 2026-12-09 |
| TASK-033 | [Post-pilot integrated validation](#task-033--post-pilot-integrated-validation) | `test/post-pilot-integration-validation` | 2026-12-08 |
| TASK-035 | [MCP client-compatible contracts](#task-035--mcp-client-compatible-contracts) | `feat/imp-035-mcp-client-contracts` | 2026-12-09 |
| TASK-039 | [Actionable and safe MCP diagnostics](#task-039--actionable-and-safe-mcp-diagnostics) | `feat/imp-039-actionable-diagnostics` | 2026-12-09 |
| TASK-040 | [Telemetry consistency and measurement integrity](#task-040--telemetry-consistency-and-measurement-integrity) | `feat/imp-040-telemetry-consistency` | 2026-12-09 |

## TASK-001 — Repository bootstrap

- Task — [TASK-001](TASKS.md#task-001--repository-bootstrap).
- Owner — bootstrap session. The repository owner created the private repository.
- Worktree — `/workspace/bugatlas-github` on `docs/TASK-001-record-integration` with the private BugAtlas repository as `origin`. Local `main` was synchronized to the integrated commit.
- Reference — integrated commit `d72f632331b2c9783149d02bd0fa0760b2957a38`, with successful checks on PR head `ff3f2307eafb81682b6a2a40d66ef8d85dc6eef8`.
- State — package, tests, CI and documentation are implemented and locally validated. The private repository and active inherited workflow are verified. The bootstrap PR is merged. All five PR checks and both post-merge workflows passed. The PR has an empty review history, and the branch is unprotected. [PR #1](https://github.com/DouglasScholl/BugAtlas/pull/1)
- Changes — the bootstrap changes are available in PR #1. Key paths include `src/bugatlas/`, `tests/unit/`, `pyproject.toml`, `uv.lock`, `.github/workflows/python.yml`, and the template's documentation, adapter and review files.
- Decisions — local-first module boundaries, Git-backed context and phased dependencies. [ADRs](../decisions/README.md)
- Verification — see the [post-merge checkpoint](CHECKPOINTS.md#task-001--post-merge-verification) for the integrated SHA and Actions runs.
- Repository administration — GitHub returned HTTP 403 for description, topics and the update that would require the five checks and an independent approval on `main`. The PR author is the only registered collaborator.
- Next action — the owner should configure the repository safeguards and arrange an independent review of the integrated bootstrap. Record the outcome and follow the review procedure for pending changes. Follow the [contribution workflow](../../CONTRIBUTING.md#commits-and-pull-requests).
- Follow-up — keep TASK-001 `BLOCKED` until the governance and review items are resolved. Leave [TASK-002](TASKS.md#task-002--define-the-knowledge-foundation) in the backlog pending Phase 02 authorization.

## TASK-002 — Knowledge foundation

- Task — [TASK-002](TASKS.md#task-002--define-the-knowledge-foundation).
- Integrated reference — [PR #3](https://github.com/DouglasScholl/BugAtlas/pull/3), merged into `main` at `27b07e557c4cf282f6f39217205a17f2ed942e06`.
- Verification — Python passed on the PR and on the merge commit. The inherited PR evidence check failed before and after the merge. The post-merge push ran the structure check. [Checkpoint](CHECKPOINTS.md#task-002--integration-and-remediation)
- Corrective branch — `fix/knowledge-foundation-remediation`. Advisory heuristic categories and explicit links have a documented consumer rule. The [review](../KNOWLEDGE_REVIEW.md#phase-021-review) records each flagged link and the priority fixture observations.
- Next action — confirm hosted checks on the corrective PR and arrange an authorized independent review. The owner should verify and configure the required checks and independent approval on `main`. The historical PR evidence gap remains recorded in the checkpoint.
- Follow-up — [PR #4](https://github.com/DouglasScholl/BugAtlas/pull/4) integrated at `91a78124d37db25fdf894888f4701196f5b16767` with passing push workflows. The latest PR #3 evidence check passed after a retrospective description correction. Catalog records still carry `needs_human_review`.

## TASK-003 — Contextual knowledge retrieval

- Reference — `feat/contextual-retrieval-engine`, from Phase 02.1 merge `91a78124d37db25fdf894888f4701196f5b16767`.
- Deliverable — local catalog index, explainable retrieval API and CLI, 36 judged evaluation contexts, tests and CI smoke checks. [Retrieval](../RETRIEVAL.md) · [Evaluation](../RETRIEVAL_EVALUATION.md)
- Next action — verify the corrective evidence and Phase 03 hosted checks, obtain an independent human review and confirm the repository safeguards. Integrate under the contribution procedure. Phase 04 needs separate authorization.

## TASK-004 — MCP STDIO adapter

- Base — [PR #5](https://github.com/DouglasScholl/BugAtlas/pull/5) merged at `7deecc24f55a4a7a8a5f44701a14fc1bb1d4da77`.
- Delivery — `feat/mcp-server`, official SDK, tool contracts, local demo and CI checks. [MCP guide](../MCP.md)
- Next action — Check the current PR head, obtain human review of the workflow change and confirm repository safeguards before merging. Phase 05 requires separate authorization.

## TASK-005 — Agent Skills

- Owner and branch — Phase 05 session on `feat/agent-skills`, based on the integrated Phase 04 main at `5f2aef1`.
- Changes — six self-contained skill directories with local resources, validation and evaluation CLI, example report and three workflow walkthroughs, 24 behavioral cases, and CI validation for the source suite. [Installation](../../skills/README.md) · [Architecture](../AGENT_SKILLS.md)
- Evidence — baseline, structural validation, upstream spec validator, local MCP contract validation and test coverage are in the [checkpoint](CHECKPOINTS.md#task-005--skill-validation). The [evaluation report](../../evaluation/skills/report.json) records pending trials.
- Remaining review — the current PR head needs passing hosted checks, confirmed safeguards and independent human review for the CI changes. Local validation does not establish agent activation or behavioral improvements.
- Next action — review and integrate Phase 05 using the existing contribution procedure. Use pinned host setups for optional supervised trials. Keep Phase 06 pending separate authorization.

## TASK-006 — Heuristic engine

- Branch — `feat/heuristic-engine`, based on integrated Phase 05 at `60d98da`.
- Changes — 32 rules and a reusable template, scoped compatibility and generation, compact and detailed explanations, Python and CLI entry points, 3 new MCP tools, and updates to four Agent Skills. [Architecture and examples](../HEURISTIC_ENGINE.md)
- Evidence — [checkpoint](CHECKPOINTS.md#task-006--heuristic-engine-verification), [offline measurements](../../evaluation/hypotheses/README.md) and [ADR 0008](../decisions/0008-bounded-contextual-hypotheses.md).
- Open review — verify current-head CI and repository safeguards and obtain independent human workflow approval. Independently review the new rule catalog and fixture judgments before interpreting them as measures of practical QA quality.
- Next action — integrate Phase 06 through the contribution workflow. Session and coverage management is the next implementation phase and requires separate authorization.

## TASK-007 — Persistent sessions

- Branch — `feat/session-coverage-management`, based on integrated Phase 06 at `06ee288`.
- Changes — independent SQLite migrations and revisions, append-only history, exact write replay, explicit coverage, scoped recommendations and portable QA reports. CLI and MCP share the domain service. Six Agent Skills can recover and continue sessions. [Architecture and procedures](../SESSIONS.md)
- Evidence — [local results](CHECKPOINTS.md#task-007--session-verification) and the [executed recovery demonstration](../../evaluation/sessions/stdio-demo.json).
- Open review — verify hosted checks and repository safeguards on the current PR, then obtain independent workflow approval. Recorded measurements describe local fixture mechanics and latency.
- Next action — integrate Phase 07 through the established review workflow. The Phase 08 autonomous benchmark needs separate authorization.

## TASK-011 — Pilot session and MCP reliability

- Task — [TASK-011](TASKS.md#task-011--pilot-session-and-mcp-reliability), Phase 09.4.2.
- Branch — `fix/pilot-session-and-mcp-reliability`, merging current `main` at PR #12 merge `523724f`.
- Verified root causes and limits — the protocol adapter erased Pydantic field diagnostics; session context writes accepted only full replacements; the skills did not clearly explain coverage-first investigation registration and explicit agent-reported counters. The original Windows database and rejected pilot payloads were unavailable, so exact per-call causes remain unverified. See [pilot hardening](../PILOT_HARDENING.md).
- Changes — structured pre-execution errors, progressive context patches with opt-in replacement, expanded tool descriptions and focused session-management guidance, official-client STDIO lifecycle regression across server restart.
- Current-base validation — 228 tests passed on Linux CPython 3.12.14 with 92% package statement coverage. Ruff, strict Mypy, package resource validation, catalog/rule/skill checks, hypothesis/retrieval smokes, index checks, MCP/session demos, template validation, and Linux wheel/sdist install smokes passed. Details are in the [checkpoint](CHECKPOINTS.md#task-011--pilot-hardening-verification).
- Privacy and scope — no Almost Works source, challenge solution or ground truth was accessed. The regression is synthetic and records zero browser interactions.
- Integration — [PR #13](https://github.com/DouglasScholl/BugAtlas/pull/13) merged at `3029dd68e5b5335e5b70679df9fd72613ed16a96`. Python 3.12/3.13/3.14, Linux/macOS distribution install, and template checks passed. Windows package smoke failed at the same step as merged PR #12; GitHub logs returned HTTP 403, so the underlying error is unavailable. PR review history was empty; record as a governance follow-up.
- Next action — Phase 09.4.2 is integrated. Keep the independent-review follow-up visible and continue with authorized Phase 09.4.3 work.
## TASK-008 — Installation and onboarding documentation

- Task — [TASK-008](TASKS.md#task-008--installation-and-onboarding-documentation).
- Owner and branch — current session, `docs/installation-and-onboarding`, based on local commit `6c1d020`.
- Changes — redesigned README and Brazilian Portuguese summary; private-checkout installation guide; Codex, Claude Code, Cursor and generic MCP client guides; Getting Started; prompt cookbook; Almost Works Blind Mode procedure; troubleshooting; roadmap/project-state updates; and ADR 0010 for distribution boundaries.
- Audit finding — the locked runtime dependencies and project CLI entry point are declared in `pyproject.toml`. Python uses standard-library SQLite. The knowledge catalog and combination rules are checkout files and not included in the wheel; skills are distributed as source folders. The documented complete installation is therefore an authenticated private checkout with `uv sync --locked`, not `uvx`, `pipx`, or a registry package.
- Almost Works — `DouglasScholl/almost-works` exists as a separate private repository. Its README and `docs/INSTALLATION.md` say Docker Compose v2 is the recommended route, default mode is Blind, and demo accounts require an operator-selected password. No hidden evaluation materials or application assets were copied.
- Verification — clean Linux source-checkout install succeeded with uv 0.13.9, CPython 3.12.14 and SQLite 3.53.1. The temporary uv cache was directed to `/tmp` because the environment's default cache is read-only. Catalog validation passed (100 patterns, 25 heuristics); skills passed after copying all six folders to an isolated skills directory; SQLite index built and validated; CLI session creation/checkpoint/report passed. The SDK MCP smoke initialized STDIO, discovered 22 tools and invoked seven calls including `generate_test_hypotheses` (one result). The two-client session demonstration passed recovery, coverage and detailed report assertions. Hypothesis smoke validated 44 fixtures and evaluated seven cases. Retrieval smoke passed. Ruff, format, Mypy, skill/evaluation/rule/catalog validators passed. Pytest passed all 219 tests in 81.76 seconds (96% aggregate coverage). `python3 -I scripts/validate-template.py` and `git diff --check` passed.
- Platform and integration limits — only Linux execution was available. Windows PowerShell and macOS commands were documented but not run. Codex, Claude Code, Cursor and Playwright MCP host execution and activation remain unverified. Almost Works repository instructions were reviewed and a separate local Blind Mode Compose build was attempted; it failed before launch because the container's uv could not verify the package-index certificate (`UnknownIssuer`). The separate clone was removed; no app source, data, image, or hidden evaluation material was copied into BugAtlas.
- Distribution finding — the runtime package installs from the private source checkout using `uv sync --locked`. The wheel does not bundle the catalog/rules or skill directories, so `uvx`, `pipx`, and registry installation are not complete user paths. See [ADR 0010](../decisions/0010-private-checkout-distribution.md).
- Repository workflow — [PR #10](https://github.com/DouglasScholl/BugAtlas/pull/10) merged to `main` at `6fd55d5`; all three Python matrix checks and both template checks passed. The review decision was empty at merge. Branch-protection inspection remains unavailable after HTTP 403. The repository remains private.
- Next action — Phase 09.1 is integrated. Phase 09.3 distribution work is tracked separately as TASK-010; keep repository visibility unchanged.

## TASK-009…16120 tokens truncated…abase or frozen pilot-file changes.
- Validation — three existing synthetic regressions passed on Windows CPython 3.12.16 using official MCP SDK and isolated temporary SQLite (`test_explore_next_omitted_and_null_observations_are_accepted`, `test_relationship_requires_valid_evidence_or_explicit_inference`, `test_complete_workflow_survives_restart_and_batch_retry`). `git diff --check` passed. `py -I scripts/validate-template.py` was attempted but reports CRLF/LF final-newline errors across the repository's existing checkout files; the new retrospective's trailing whitespace was removed. Hosted CI and independent review were not run.
- Delivery — documentation-only draft PR against `main`; keep unmerged pending the existing review policy. Concrete next action: inspect the created PR diff and review its independent links/findings.

## TASK-035 — MCP client-compatible contracts

- Objective — implement Phase 09.4.10.2 / IMP-035 only. Preserve typed input, authorization, sanitization and runtime start/resume rules while reducing published schema duplication. The Pilot 04 client cause is unconfirmed; do not claim actual Codex compatibility without observing its tool representation.
- Base/branch — fetched `origin/main` `84b4c6b51ed89fa0271d1dbed414ef53f1821878`; `feat/imp-035-mcp-client-contracts`.
- Decision — retain one `{request: ...}` typed request, remove mode-specific JSON Schema `allOf`/`if`/`then` and enforce required field combinations at runtime; make `Text`, `Label`, `Term` reusable `$ref` definitions. The server still forbids unknown fields, ambiguous/contradictory authorization, unsafe sanitized text, missing start/resume semantics, altered authorization digests and incorrect idempotent request replays.
- Baseline/evidence — before and after SDK `tools/list` captures plus schema metrics at [baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#imp-035--mcp-client-compatible-initialization-contract). Four-tool schemas 65,536 → 30,976 bytes (−52.7%); start 29,845 → 14,116; explore-next 18,501 → 9,900; outcomes 15,555 → 5,314; finish 1,635 → 1,646. Sanitizer pattern duplication 35 → 7 in start. Snapshots use equal compact JSON serialization.
- Files — runtime models and STDIO test; schema capture script and synthetic snapshots; MCP/workflow/audit/improvement/roadmap/Skill docs and task/checkpoint updates. Pilot and target application data remain untouched.
- Validation — Linux CPython 3.12.14 full suite: 401 passed in 276.30 s at 87% coverage. Focused MCP/auth/session/Skill tests: 109 passed; two final schema/example checks passed after PEP 695 aliases. Ruff lint and 261-file formatting, strict Mypy (41 source files), six Skills/51 fixtures, 102 patterns/26 heuristics, 32 rules, resource sync, release metadata, template links, 651-path collision scan and hypothesis smoke passed. Wheel/sdist (399,738 / 253,675 bytes), distribution validation, outside-checkout install, MCP/doctor, `uv tool install`, `uvx` and `git diff --check` passed.
- Client status — Cloud desktop inventory showed no Codex client application. Actual tool representation and real-client smoke remain pending; SDK success is not proof of Codex compatibility. No target application was accessed and no Playwright was launched.
- Delivery — implementation commit `428b72c6df5ecf58663976e8f5bd59b49df1ef08` is pushed to private draft [PR #38](https://github.com/DouglasScholl/BugAtlas/pull/38), based on `84b4c6b51ed89fa0271d1dbed414ef53f1821878`. No hosted checks or independent review are recorded; keep unmerged.
- Next action — obtain independent review and address findings. Real Codex tool representation and client smoke remain pending because no Codex app was available in the Cloud desktop. Hosted Actions is owner-disabled.

## TASK-036 — Authorized condition discovery

- Objective — deliver Phase 09.4.10.3 / IMP-036 only. Fix the confirmed Pilot 04 condition-allowlist limitation while retaining bounded authorization and IMP-035's compact MCP contract.
- Base/branch — latest `origin/main`, including IMP-035 PR #38 merge `f1ffaed`; `feat/authorized-condition-discovery`.
- Decision — opt-in `Target.discover_conditions` defaults false. Ordinary functional variations can become planning opportunities only within authorized target, component, operation, exclusions and the saved discovery policy. Structured exclusions always win. Observations do not grant permissions; labels remain semantically limited and are not trusted as security boundaries. See [ADR 0027](../decisions/0027-authorized-condition-discovery.md).
- Compatibility — `conditions=[]` remains an empty allowlist. New policy false is omitted from canonical digest to preserve legacy digests; old sessions load with discovery disabled. True is included in manifest/digest and persists through context, checkpoint, resume, handoff, import/export and SQLite recovery. No historical manifest is rewritten.
- Diagnostics — structured bounded reason codes explain why an opportunity is out of scope while generic rejection messages avoid echoing user input.
- Validation — full suite after PR review fixes: 408 passed, 87% coverage. Ruff check/format, Mypy, template, Skills/fixtures, knowledge/rules, package resources, hypothesis smoke, collision, distribution build/validation and wheel/sdist runtime smoke all passed. Official SDK real-STDIO tests use fictional applications and temporary SQLite. SDK schema capture: 31,063 bytes vs 30,976 after IMP-035 (+87 bytes / +0.28%). Exact commands/results are in [TASK-036 checkpoint](CHECKPOINTS.md#task-036--authorized-condition-discovery-checkpoint) and [MCP baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md).
- Delivery — implementation commit `d1aea61ea75172f03a756acdb7ebf8a2af7d19ea` and review-fix commit `3968caa42da89a66d8bafab3731c06f14dceafe5` are pushed to [PR #39](https://github.com/DouglasScholl/BugAtlas/pull/39). Both review threads are resolved.
- Pending — independent review and any follow-up fixes. Do not merge. GitHub Actions is owner-disabled; no hosted status or independent review is claimed. Actual Codex client representation was not verified.
- Next — review PR diff, address automated or human review findings, and keep bounded policy/digest/backward compatibility checks intact.

## TASK-037 — `explore_next` contract reliability

- Objective — deliver Phase 09.4.10.4 / IMP-038 only. Improve predictable invocation, relationship validation, candidate retrieval, mutation recovery and response/request efficiency while preserving bounded authorization, provenance and idempotency.
- Base/branch — latest fetched `origin/main` at PR #39 merge `bc8e622`; `feat/imp-038-explore-next`.
- Decision — retain the existing typed four-tool contract and add default-on `register_candidates` for backward compatibility. Set it false to return a recommendation without creating investigations. Keep observation writes requiring revision plus request ID; enforce supplied revision on no-write requests and preserve the ledger's replay-before-revision check for exact writes. Reject detail requests combined with fields that can mutate or alter shortlist planning. Validate relationship references before writing.
- Evidence limits — Pilot 04 rejection arguments are unavailable. Reproduced validation failures use generic fictional fixtures and temporary SQLite; they are not attributed to historical calls. No historical DB or Almost Works data was inspected.
- Review fixes — two automated suggestions were accepted: exact writes now reach the idempotency ledger before stale-revision checks, and recovery guidance reports the latest revision available. STDIO replay and injected partial-failure tests cover both paths.
- Validation — full suite 413 passed; exact replay and injected post-commit failure both verified. Ruff, Mypy, template, Skills, knowledge/rules, hypothesis smoke, wheel/sdist and isolated distribution smoke passed. Schema grew 990 bytes (+3.2%); wheel/sdist 405,594 / 259,576 bytes. Full measures are in [baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094104--imp-038-explore_next-contract-reliability) and [checkpoint](CHECKPOINTS.md).
- Delivery — implementation commit `cbf421f`, review-handoff commit `935a591`, and review-fix commits `db03a41` and `4a6559e` are pushed to private [PR #40](https://github.com/DouglasScholl/BugAtlas/pull/40). PR is open and unmerged; independent human review and hosted checks are pending.
- Next — obtain independent review and address findings. Hosted CI is owner-disabled and actual Codex-client compatibility remains unverified. IMP-037 stays planned and out of scope.
## TASK-038 — Spontaneous investigation registration

- Date/base — 2026-12-09; branch `feat/imp-037-spontaneous-registration`, based on fetched `origin/main` at PR #40 merge `f5aea4b`.
- Scope — Phase 09.4.10.5 / IMP-037. No pilot database, Almost Works app/ground truth, browser, new pilot, general planner ranking, telemetry redesign, broad response optimization, UI, Context Engine, or vault integration.
- Design — optional `explore_next.discovery` registers a manual-source investigation after checking the saved manifest, exact opportunity, observation references/evidence and structured exclusions. It retains spontaneous provenance and starts the investigation for validation. It does not fabricate a planner hypothesis, outcome, or finding. The four high-level MCP tools remain unchanged. Alternatives are recorded in [ADR 0029](../decisions/0029-spontaneous-investigation-registration.md).
- Evidence — official SDK STDIO test with fictional parcel data and temporary SQLite demonstrates authorized condition discovery, blocked target/component/operation/excluded-condition requests, missing evidence, revision conflict, post-restart exact replay, distinct defects on one surface, one confirmed finding and one inconclusive outcome, and final checkpoint consistency. 13 calls: 7 accepted, 6 intentionally rejected, 1 recovery, 0 low-level fallback; 9,499 request bytes, 12,245 response bytes. The current final schema capture after EvidenceID typing is 33,649 bytes total; `explore_next` is 12,486 bytes. See [IMP-037 baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094105--imp-037-spontaneous-registration).
- Review fixes — the eight-handle evidence ceiling is checked before persistence in both outcome paths; candidate IDs associated with spontaneous investigations now persist separately from source provenance and resolve through outcomes/details/planner history; recovery validation permits the precise spontaneous evidence saved before outcomes.
- Validation — Linux CPython 3.12.14: 419 tests passed in 288.65 s at 88% coverage; Ruff lint/format, Mypy (35 files), Skills (6/52 scenarios), knowledge/rules, hypothesis smoke, template/resource/case-collision checks and MCP contract regressions passed. `git diff --check` passed. The latest wheel/sdist built and isolated distribution smoke passed. Hosted Actions remains owner-disabled; independent review has not happened.
- Delivery — implementation commit `cbc1515` and review-fix commit `9bdd9ab` are pushed to open [PR #41](https://github.com/DouglasScholl/BugAtlas/pull/41); both inline review threads are answered and resolved. Keep it unmerged pending independent review. Actual Codex-client compatibility is not verified.

## TASK-039 — Actionable and safe MCP diagnostics

- Task — [TASK-039](TASKS.md#task-039--actionable-and-safe-mcp-diagnostics), Phase 09.4.10.6 / IMP-039.
- Base — confirmed PR #41 merge `ae78438cfe7226f6ee228bd9e22410664ee53c95`.
- Status — implementation and local validation are complete on `feat/imp-039-actionable-diagnostics`; final suite and package results are in the [checkpoint](CHECKPOINTS.md#task-039--actionable-and-safe-mcp-diagnostics-checkpoint). The exact historical rejected arguments are unavailable; no historical database was accessed. See [diagnostic contract](../MCP_DIAGNOSTICS.md) and [ADR 0030](../decisions/0030-actionable-safe-mcp-diagnostics.md).
- Delivery — implementation `7ec566d391332b19704a60e65782977f0c015574` and documentation `2a5e23062296d47810faa568e94275425b1f9d5e` are on open private [PR #42](https://github.com/DouglasScholl/BugAtlas/pull/42). It was opened at the documentation commit; GitHub reported a clean PR with no review decision or checks.
- Next — obtain independent review and address findings. Keep it unmerged. Hosted Actions remains owner-disabled; do not claim CI or actual Codex compatibility.

## TASK-040 — Telemetry consistency and measurement integrity

- Task — [TASK-040](TASKS.md#task-040--telemetry-consistency-and-measurement-integrity), Phase 09.4.10.7 / IMP-040.
- Base — confirmed PR #42 merge `bae0b7499c0171896a87ae2537a554273a4ac906`.
- Work — shared report/checkpoint/finish telemetry enrichment; explicit persisted snapshot semantics; additive response-size reasons and legacy unavailable migration; one physical event per dispatch, with unassociated pre-session failures unattributed. See [ADR 0031](../decisions/0031-telemetry-measurement-boundaries.md), [telemetry report](../TELEMETRY.md), and [synthetic baseline](../MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094107--imp-040-telemetry-consistency).
- Validation — final full suite, local quality gates, schema sizes, microtest and distribution smoke are recorded in the [TASK-040 checkpoint](CHECKPOINTS.md#task-040--telemetry-consistency-and-measurement-integrity-checkpoint). Results are synthetic and local; no agent exploratory benchmark or actual Codex compatibility claim.
- Delivery — code commit `7479168d452c60eb363c191aeedf818b72fd27aa`, documentation commit `cbfdd5510c2753fa934a17161cc7d463adfba4c1`, and review correction `9b89009` are pushed to private [PR #43](https://github.com/DouglasScholl/BugAtlas/pull/43), based on `bae0b7499c0171896a87ae2537a554273a4ac906`. The automated finding is answered and resolved; the PR is open and unmerged. Independent human review and hosted checks are absent.
- Next — obtain independent review and address findings. Keep unmerged; GitHub Actions is owner-disabled. Do not claim actual Codex compatibility or hosted CI success.

## TASK-041 — MCP response efficiency and progressive disclosure

- Task — [TASK-041](TASKS.md#task-041--mcp-response-efficiency-and-progressive-disclosure), Phase 09.4.10.8 / IMP-041.
- Base — confirmed `origin/main`/PR #43 merge `9e9cc70ea81dd648133343611bacf2bfafb24841`; work branch `feat/imp-041-mcp-response-efficiency`.
- Work — optional `explore_next.response_profile=compact`; the default standard result remains compatible. Candidate detail by the existing stable ID remains complete. Scope, digest, exclusions, discovery eligibility, lifecycle, budget, outcome eligibility, exact oracle, observation refs and next action stay in compact output. See [ADR 0032](../decisions/0032-progressive-mcp-response-profiles.md), [workflow](../SIMPLIFIED_MCP_WORKFLOW.md#imp-041-paired-response-profile-evaluation), and [paired artifacts](../../evaluation/response-efficiency/phase-09-4-10-8-before.json).
- Evidence — equivalent planner recovery/outcome/completion journey: 24 calls both ways; requests 10,005→10,063 B; successful structured results 78,280→77,768 B; combined −454 B (−0.51%). Shortlist 6,427→5,910 B (−8.04%), detail calls 1→1; full detail 3,726→3,720 B. Five-call journey saves 58 combined B. Four input schemas 33,649→33,944 B (+295; +0.88%).
- Validation — full local suite: 430 passed at 89% coverage; contract/diagnostics/telemetry subset: 21 passed; Skills, knowledge, hypothesis, template, resources, Ruff, strict Mypy, distribution archive checks and outside-checkout smoke passed. Full evidence is in TASK-041.
- Delivery — implementation commit `334d45f4d792d069e35a33a81de2409bfc487a22` and documentation commit `33cf58a0d934277fc4e9e185994674849c0a132f` are pushed to [PR #44](https://github.com/DouglasScholl/BugAtlas/pull/44), open against `main` at confirmed base `9e9cc70ea81dd648133343611bacf2bfafb24841`.
- Next — obtain independent review and address findings. Hosted CI and actual Codex-client compatibility are not claimed.

## TASK-042 — Integrated validation and Pilot 05 readiness

- Task/base — [TASK-042](TASKS.md#task-042--integrated-client-validation-and-pilot-05-readiness), Phase 09.4.10.9, confirmed PR #44 merge `72af46b8c95f20356a18b8a0d68234e0156d626a`.
- Changes — added installed-distribution SDK/STDIO regression runner, official client runbook, blind synthetic ParcelDesk fixture and split agent/evaluator materials, traceability report, Pilot 05 readiness gate and blocker register. Updated task/checkpoint/project/roadmap/backlog records.
- Validation — 431 tests passed in 315.17 s at 89% coverage on Linux CPython 3.12.14; static and project checks passed. Installed wheel runner passed seven official-SDK workflow tests. Distribution wheel and sdist smokes passed.
- Actual client result — Codex CLI 0.172.0-alpha.2 failed app-server initialization at a read-only Codex home before MCP discovery. No BugAtlas call occurred. Do not copy authentication or relax the host filesystem restriction. Use the Windows runbook on the operator's supported machine; all real-client and autonomous behavior results remain pending.
- Readiness — bounded exploratory Pilot 05 PENDING; formal comparative benchmark FAIL/NO-GO. No browser instrumentation, independent review or control/adjudication evidence is claimed.
- Git state — the workspace checkout began on `work` at `9e9cc70`; PR #44 was confirmed at `72af46b8...` and its tree was materialized. Branch creation failed because `.git/index.lock` is on a read-only filesystem. No commit, push or PR was created. Preserve workspace files and continue from a writable checkout at the confirmed SHA; compare files before transfer and rerun the installed-wheel runner plus full suite after resolving any differences.
