# Roadmap

| Phase | Milestone | Scope |
| --- | --- | --- |
| 01 | Repository Bootstrap | Generate the repository, document architecture and standards, scaffold the Python package and validate local checks and CI. |
| 02 | Knowledge Foundation | Define a defect taxonomy and versioned knowledge schemas. Add original patterns and heuristics, catalog validation, statistics and contribution guidance. |
| 03 | Retrieval Engine | Contextual indexing, filtering, ranking and retrieval with reproducible evaluation. See the [retrieval guide](RETRIEVAL.md). |
| 04 | MCP Server | Expose the catalog and contextual retrieval through local MCP STDIO. [MCP guide](MCP.md) |
| 05 | Agent Skills | Six portable exploratory QA skills, offline validation and behavioral evaluation fixtures. [Agent Skills](AGENT_SKILLS.md) |
| 06 | Heuristic Engine | Combine compatible testing dimensions into contextual hypotheses with explainable ranking and offline evaluation. [Heuristic engine](HEURISTIC_ENGINE.md) |
| 07 | Session and Coverage Management | Persist hypotheses, findings and context, measure scoped opportunity coverage and recover across agents. [Sessions](SESSIONS.md) |
| 08 | Benchmark Framework | Prepare a reproducible, model-independent comparison protocol, isolated collection workflow and deterministic per-run evaluator for Playwright-only, Skills-only and full BugAtlas arms. Keep evaluator truth external and do not copy application materials into BugAtlas. No agent trials or cross-arm analytics are included. See [benchmark preparation](../benchmark/README.md). |
| 09 | Adoption and Release Preparation | Complete user-facing documentation, security review, distribution and installation experience, and release validation. Phase 09.3 packaging work is being prepared on [TASK-010](agents/TASKS.md#task-010--packaging-and-installation-experience). Repository publication remains a separate decision requiring explicit owner authorization. |

The GitHub repository must stay private until the project owner explicitly authorizes publication. See [project state](PROJECT_STATE.md) for progress and the [task board](agents/TASKS.md) for work that can be claimed.

## Phase 09.6.7 and next priority

Phase 09.6.7 validates the merged contextual applicability implementation and prepares
operator-led practical exploration. Its diagnostic protocol is future-only and separate
from the frozen benchmark. After this phase, the priority is to run authorized practical
tests, review their reports and telemetry, and fix only concrete failures, measured
inefficiencies or demonstrated limitations. Defer Inspector, graphical UI, Knowledge
Packs, multi-agent orchestration, continuous monitoring and speculative architectural
extensions. Add no catalog entries, MCP tools, Skills, planners or runtime dependencies
without practical evidence. Preserve [Pilot 05 readiness](PILOT_05_READINESS.md) and
formal benchmark safeguards. See the [Phase 09.6.7 readiness report](PHASE_09_6_7_READINESS.md).

## Current product priorities

BugAtlas's primary mission is effective and efficient exploratory software testing.
Prioritize defect-discovery effectiveness, contextual relevance, investigation depth,
evidence quality, false-positive reduction, token and interaction efficiency, and
validation with real agents. After Phase 09.6.7, use an empirical test-measure-correct
cycle before adding speculative capabilities. Defer Inspector, graphical UI,
multi-agent orchestration, Knowledge Packs and continuous monitoring until practical
testing results justify them. Preserve existing benchmark-readiness requirements and
outstanding Pilot 05 dependencies; this reprioritization does not waive either gate.

## Phase 09.4 — Pilot hardening

| Subphase | Milestone | Scope |
| --- | --- | --- |
| 09.4.2 | Technical Hardening After Pilot Testing | Actionable MCP validation, progressive session updates, reliable investigation and coverage tracking, checkpoint consistency, recovery guidance, and a controlled STDIO integration regression. See [verified findings](PILOT_HARDENING.md). |
| 09.4.3 | Exploratory Intelligence Refinement | Context normalization and retrieval, grounded hypotheses, investigation depth, budget-aware recommendations, adaptive skills, and reproducible fictional evaluation. See [phase evidence](EXPLORATORY_INTELLIGENCE.md). |
| 09.4.6.2 | Observation and Relationship Engine | Record progressive, provenance-aware observations, structured variation dimensions and cited or explicitly inferred functional relationships in persistent sessions. Prepare for future systematic variation without implementing hypothesis generation. See [schema and semantics](OBSERVATIONS.md). |
| 09.4.6.3 | Invariant and Hypothesis Engine | Turn observations, relationships, catalog rules and domain-independent invariants into bounded, sourced investigations with explicit oracle confidence and input variation. See [planner contract and evaluation](HYPOTHESIS_PLANNER.md). |
| 09.4.6.4 | Simplified MCP Workflow | Compose session, observation, retrieval and hypothesis services into compact start, explore, batch outcome and finish operations while preserving authorization, evidence, revision and recovery contracts. See [workflow contract and evaluation](SIMPLIFIED_MCP_WORKFLOW.md). |
| 09.4.6.5 | Adaptive Planning and Coverage | Rank existing candidates using persisted observations, outcomes, variation executions, uncertainty and budgets; track systematic variation states and independent evidence coverage dimensions through the existing four high-level MCP tools. See [planner contract and evaluation](HYPOTHESIS_PLANNER.md#adaptive-planning-and-recorded-variation-outcomes-phase-09465). |
| 09.4.6.6 | Agent Skills Refactoring | Align all six skills with observation-driven, invariant-based and adaptive exploration through the four high-level MCP tools; improve observation quality, budgets, evidence discipline, coverage interpretation, behavioral scenarios and packaged resources. No new tools or browser integration. |
| 09.4.6.7 | Integration and Validation | Verify the complete adaptive workflow through official MCP STDIO, persistent stores, source and package installs, cross-domain fictional sessions, skill contracts and release gates. Prepare the third pilot without running it. See [validation report](INTEGRATION_VALIDATION.md). |
| 09.4.6.8 | Runtime Observability (IMP-028) | Add domain-independent guidance to correlate visible behavior, supported browser network/response summaries and console signals after meaningful operations; preserve functional oracles, privacy, capability limits, browser-call budgets and equal availability across experimental arms. Add no browser integration, public MCP tools, or benchmark evaluator redesign. |
| 09.4.7.2 | MCP Contract Audit (TASK-026) | Verify reported MCP contract findings using synthetic cases, official SDK STDIO and isolated SQLite; document uncertainties and corrective backlog IMP-029–034. PR #29 merged at `658cb20`. |
| 09.4.8.1 | Contract Regression Baseline (TASK-027) | Preserve the audited runtime and skill/catalog revisions, turn findings into passing baseline characterizations, document future acceptance criteria and agent-facing scripted payload/call measures. No corrective behavior changes. |
| 09.4.8.2 | Authorization Hardening (IMP-031 / TASK-028) | Preserve request-recorded authorization manifests, reject structured conflicts and unresolved restrictions, support explicitly scoped component discovery, and retain legacy compatibility without claiming human approval or external enforcement. No browser/agent trials or Phase 09.4.8.3. |
| 09.4.8.3 | MCP Contract Usability (IMP-029/030 / TASK-029) | Make initialization requirements, input constraints, diagnostics, candidate eligibility, oracle provenance and evidence handles usable through public contracts. Preserve IMP-031 guarantees, Skills Only compatibility and unresolved omitted/null observation behavior. Validate with official SDK STDIO and temporary SQLite; no browser or agent trials. |
| 09.4.8.4 | Exploration Lifecycle (IMP-032/034 / TASK-030) | Separate session/investigation/opportunity completion, incomplete discovery, remaining effort and actual termination; integrate bounded deterministic discovery into the adaptive planner; expose cross-batch observation IDs; require explicit acknowledgment of known unresolved work while allowing justified early completion. Preserve IMP-031 and legacy contracts. |
| 09.4.8.5 | Telemetry and Accounting (IMP-033 / TASK-032) | Record bounded server-observed MCP dispatch metadata separately from agent-reported interactions and explicit host/agent measurements. Preserve missing statuses, session/authorization guarantees and frozen benchmark records. No Inspector UI or browser integration. See [telemetry](TELEMETRY.md). |
| 09.4.8.6 | Integrated Validation (TASK-033) | Validate post-pilot hardening using official MCP SDK STDIO, fictional domains and temporary SQLite; assess Skills, public contracts, telemetry, persistence and installation; record limitations and prepare a separate pilot runbook. Do not execute the pilot or benchmark. See [validation](POST_PILOT_VALIDATION.md). |
| 09.4.10.1 | Pilot 04 Technical Retrospective (TASK-034) | Read-only, evidence-driven review of initialization, explicit authorization, discovery lifecycle, `explore_next`, telemetry and payload efficiency. Deliver findings and an ordered implementation roadmap; no runtime changes. See [retrospective](PILOT_04_RETROSPECTIVE.md) and [new IMP proposals](IMPROVEMENTS.md#phase-094101--pilot-04-retrospective). |
| 09.4.10.2 | Client-Compatible Schemas (IMP-035) | Simplify high-level initialization schemas, share typed sanitization definitions and preserve authoritative server validation. Validate with official SDK STDIO; actual Codex representation and autonomous reliability remain pending. |
| 09.4.10.3 | Authorized Condition Discovery (IMP-036) | Add explicit default-off per-target functional condition discovery, bounded by existing targets/components/operations and structured exclusions; preserve manifests, digests, old sessions and compact MCP schemas. See [ADR 0027](decisions/0027-authorized-condition-discovery.md). |
| 09.4.10.4 | `explore_next` Contract Reliability (IMP-038) | Clarify recommendation, observation-write, detail and registration semantics; validate relationship references; preserve revisions, idempotency, authorization and recovery. |
| 09.4.10.5 | Spontaneous Investigation Registration (IMP-037) | Extend `explore_next` with an optional evidence-backed spontaneous discovery that registers a persisted manual investigation only on an authorized current opportunity, then uses the existing outcome and finding validation. |
| 09.4.10.6 | Actionable Sanitization Diagnostics (IMP-039) | Explain safe validation categories and corrections without returning rejected content. Implemented locally; see [diagnostic contract and measurements](MCP_DIAGNOSTICS.md). |
| 09.4.10.7 | Telemetry Consistency (IMP-040) | Implemented locally: align checkpoint/report/finish summaries, expose pre-current-call snapshot semantics, and preserve explicit response-size unavailability. See [telemetry and synthetic reconciliation](TELEMETRY.md). |
| 09.4.10.8 | Response Efficiency (IMP-041) | Implemented locally: opt-in compact `explore_next` shortlist, with stable-ID detail retrieval and explicit omitted-field list. Paired official-SDK STDIO journeys show positive but modest net measured savings; final checkpoint/report stays complete. See [ADR 0032](decisions/0032-progressive-mcp-response-profiles.md) and [TASK-041](agents/TASKS.md#task-041--mcp-response-efficiency-and-progressive-disclosure). |
| 09.4.10.9 | Integrated Client Validation (IMP-042) | Validate scripted contracts and installed distribution, prepare a blind fictional target and real Codex runbook, and gate Pilot 05 on observed host behavior and independent accounting. SDK evidence passes; actual Codex app-server initialization is pending. See [validation report](IMP_042_INTEGRATED_VALIDATION.md) and [readiness gate](PILOT_05_READINESS.md). |
| 09.4.10.9B | Independent Browser Call Accounting (TASK-043) | Add a benchmark-only transparent STDIO proxy and append-only privacy-minimized JSONL reconciliation; calibrate four controlled calls and paired synthetic journeys. Actual Playwright and Codex Desktop integration remain pending. See [ADR 0033](decisions/0033-independent-browser-mcp-accounting.md), [proxy guide](../benchmark/browser_accounting/README.md) and [Pilot 05 gate](PILOT_05_READINESS.md). |
## Phase 09 work tracking

Phase 09.2 is TASK-009 and Phase 09.3 is TASK-010 on
[the task board](agents/TASKS.md). Phase 09.4.2 pilot hardening is TASK-011; Phase 09.4.3 is TASK-012; Phase 09.4.6.2 is TASK-015; Phase 09.4.6.3 is TASK-016; Phase 09.4.6.4 is TASK-017; Phase 09.4.6.5 is TASK-018; and Phase 09.4.6.6 is TASK-019. Browser visibility cause remains unresolved after documentation review.

Phase 09.4.6.7 integration validation is TASK-020. See the [operator checklist and pilot
protocol](THIRD_PILOT.md); the pilot itself remains unstarted.

Phase 09.5-P1 prepares benchmark methodology, contracts and synthetic fixtures as
TASK-021. It does not run the pilot or formal agent trials and does not authorize access
to application solutions or evaluator truth.

Phase 09.5-P2 (TASK-022) implements local collection, restricted-directory preparation,
opaque reviewer exports, append-only reviewer/adjudication records and deterministic
per-run metric calculation. It extends the result schema to v1.1 where v1.0 cannot
represent the required fields. Actual access control still requires an approved storage
provider and policy; this phase's Unix file modes are only local permission boundaries.
Phase 09.5-P3 (TASK-023) adds deterministic aggregation of fresh v1.2 results, compatible
cohorts, matched-arm comparisons and portable JSON/CSV/Markdown/HTML reports. It is
descriptive only; it does not start the official benchmark or third pilot.

Phase 09.5-P4 (TASK-024) validates the complete fictional CLI lifecycle, hardens output
integrity, pins randomized scheduling and adds batch evaluation through existing
services. It produces the operator runbook and a no-go readiness record. IMP-028 remains
next; freeze the final Agent Skills revision only after that work and readiness
validation.

Phase 09.4.8.1 (TASK-027) records the pre-correction MCP contract baseline, including
official-SDK STDIO characterizations, pinned runtime/Skill/catalog revisions, recovery
criteria, authorization requirements and scripted call/payload measurements. Phase
09.4.8.2 implements IMP-031 authorization preservation and scoped discovery. Phase
09.4.8.3 addresses IMP-029/030 only. Future Obsidian vault refinement and a Product Context
Engine remain deferred roadmap items; this phase does not implement them.

Phase 09.4.8.4 addresses IMP-032/034 only. Lifecycle status and discovery uncertainty are
additive; completing registered work never implies product-wide exploration completion.
The existing adaptive planner and high-level MCP workflow remain the planning path.

Phase 09.4.8.5 (TASK-032) addresses IMP-033. Server-observed calls, explicit external
reports, agent-reported investigation interactions, outcomes and coverage remain distinct.
Its local telemetry database is separate from revisioned sessions. It does not retroactively
validate pilot counts, change benchmark protocols, observe browser tools or expose an
Inspector UI.

Phase 09.4.8.6 (TASK-033) validates the merged post-pilot hardening and records a
separate pilot runbook. Local regression gates pass; pilot readiness remains NO-GO
pending independent review, hosted/platform validation, live host schemas and approval
of an isolated target. The third-pilot omitted/null observation report remains
unresolved. The equivalent control and official benchmark remain separate. Do not
start Phase 09.4.9.

Phase 09.4.10.1 (TASK-034) audits Pilot 04 records read-only and creates proposals IMP-035–042.
The technical retrospective distinguishes confirmed causes from client/host hypotheses and
unresolved historical requests. Phase 09.4.10.2 (TASK-035) implements the contract
simplification and local SDK/STDIO validation; it does not establish real Codex compatibility.
Phase 09.4.10.3 implements explicit condition discovery and scoped diagnostics. Phase
09.4.10.4 implements IMP-038 contract reliability. Phase 09.4.10.5 implements IMP-037
spontaneous investigation registration. Phase 09.4.10.7 implements IMP-040 telemetry
summary consistency and measurement boundaries. IMP-041 response optimization and
IMP-042 real-client validation remain separate follow-up phases.

## Phase 09.6 — Knowledge Mining and Catalog Expansion

| Stage | Milestone | Status and evidence |
| --- | --- | --- |
| 09.6.1 | Knowledge Mining Pilot | **Complete.** The progress record reports a 30-title pilot; cross-run uniqueness was not established. |
| 09.6.2 | Automated Curation | **Complete at the mining stage.** Candidate consistency, taxonomy and automated semantic distinctness reviews were recorded. No independent human QA review was performed. |
| 09.6.3 | Knowledge Mining and Persistence | **Complete.** A 200-title run was persisted before the following run; its summaries used generic content only. |
| 09.6.4 | Incremental Knowledge Mining | **Complete.** Twenty batches processed 1,000 titles and persisted candidates incrementally. The total across runs is 1,230; unique titles across runs remain unknown. See the approved `progress.json` and the integration report. |
| 09.6.5 | Catalog Integration and Validation | **Merged.** PR #47 integrated 12 new pattern hypotheses and 15 enrichments across 13 entries; no heuristics or taxonomy terms were added. Validation evidence and limitations are in [TASK-044](agents/TASKS.md#task-044--phase-0965-catalog-integration-and-validation) and the [report](KNOWLEDGE_CATALOG_EXPANSION.md). |
| 09.6.6 | Contextual Applicability Gate | **Implemented and locally validated.** Pattern prerequisites remain separate from retrieval relevance; target-scoped evidence distinguishes observed, documented, inferred, absent, unknown and out-of-scope. Session observations, relationships and planner structures are reused; confirmed incompatible hypotheses are not selected, and relevant unknown functionality can produce bounded discovery. Fictional cross-domain cases and synthetic catalogs of 114, 500 and 1,000 patterns were measured. See [TASK-045](agents/TASKS.md#task-045--contextual-applicability-gate) and [evaluation](CONTEXTUAL_APPLICABILITY.md). Preserve spontaneous discovery, exploratory creativity and explicit authorization boundaries. |
| 09.6.7 | Integrated Validation and Release Readiness | **Merged.** [PR #49](https://github.com/DouglasScholl/BugAtlas/pull/49) recorded integrated validation and operator readiness. Pilot 05 and formal benchmark gates remain outstanding. |

Candidate counts are hypotheses and not quotas. The approved files report 12 proposed patterns, zero proposed heuristics, 15 enrichment hypotheses for 13 entries and four already-covered hypotheses. Mining processed 1,230 titles across multiple runs without establishing cross-run uniqueness. The catalog changes do not demonstrate improved real-world defect discovery. Do not start Pilot 05 or the formal comparative benchmark under this phase.

## Phase 09.7 — Effectiveness and Usability Recovery

| Stage | Milestone | Scope |
| --- | --- | --- |
| 09.7.1 | Catalog Intelligence and Retrieval | Ground direct pattern guidance in target observations and combine it with rules, relationships and invariants. Account for applicability, prior work and empty shortlists. |
| 09.7.2 | Session and MCP Usability | Simplify restricted initialization, diagnose exact failing fields, register completed independent work atomically, and distinguish inventory, interaction and investigation coverage. |
| 09.7.3 | Installation and Setup Experience | Provide a private, guided Linux and Windows installer with revision-linked artifacts, existing Skill ownership checks and optional Codex configuration. |
| 09.7.4 | MCP Cooperation and Efficiency | Clarify the roles of application MCP servers, BugAtlas and the agent. Use compact shortlists and batch context and outcomes at meaningful decision points. |
| 09.7.5 | Integrated Practical Validation | Compare fictional SDK workflows against the original revision, validate the installed distribution and prepare independent local agent and operator checks. |

The catalog stays at 114 patterns, 26 heuristics and 32 combination rules. Keep the
graphical UI, Inspector, Knowledge Packs, multi-agent orchestration and continuous
monitoring deferred. Existing Pilot 05 and formal benchmark gates still apply.
See [Phase 09.7 evidence](PHASE_09_7_RECOVERY.md).

### Phase 09.7.6 — Frictionless Installation and Updates

Self-contained `BugAtlas-Setup.exe` (Windows) and `bugatlas-install.sh` (Linux), backed by
a private, manually triggered release workflow, with `bugatlas update`, `repair`, `doctor`
and `uninstall`. Updates are staged, verified with temporary storage and reversible with
`update --rollback`. Existing uv tool, source-checkout, Phase 09.7 and hand-written Codex
installations are migrated after confirmation. Users need no Python, Git, uv, checksums or
TOML edits. See [TASK-048](agents/TASKS.md#task-048--frictionless-installation-and-updates),
[ADR 0036](decisions/0036-frictionless-installation.md) and the
[Phase 09.7.6 report](PHASE_09_7_6_INSTALLATION.md). The Pilot 05 and formal benchmark gates
are unchanged.

### Phase 09.7.7 — Contract Usability and Target Resolution

One deterministic resolver accepts the returned canonical target ID, the exact label or
their unambiguous normalized form everywhere a workflow contract references an authorized
target. Start/resume publish the target mapping; observation arrays are accepted as
shorthand; out-of-scope context surfaces are reported immediately; `get_catalog_info`
reports the installed source revision. Authorization, exclusions and digests are unchanged.
See [TASK-049](agents/TASKS.md#task-049--contract-usability-and-target-resolution),
[ADR 0037](decisions/0037-shared-target-reference-resolution.md) and the
[Phase 09.7.7 report](PHASE_09_7_7_CONTRACT_USABILITY.md). Real-agent (Luna) validation is
pending.

## BugAtlas Recovery (R1–R7)

| Step | Scope | Status |
| --- | --- | --- |
| R2 | Architecture and contracts design (B+C direction, decisions D1–D13). | Approved with corrections. |
| R3 | Routine MCP interface: `routine`/`full` profiles, flat v2 contracts, candidate offers, atomic outcomes, structured restrictions, derived idempotency, finish gaps. See [contract](ROUTINE_MCP_CONTRACT.md) and [TASK-051](agents/TASKS.md#task-051--r3-routine-mcp-interface). | `DONE` (PR #55, PR #56) |
| R4 | Exploratory value model and a single recommendation path. See [ADR 0041](decisions/0041-exploratory-value-model-and-single-recommendation-path.md), [evaluation](../evaluation/phase-r4/README.md) and [TASK-052](agents/TASKS.md#task-052--r4-exploratory-intelligence-correction). | `DONE` (PR #57, `e69fbd8`) |
| R5 | D8; Skills consolidation for the routine contract; coordinate default-profile activation. `qa-exploration` + `bugatlas-routine`, `skills install --profile`; default stays `legacy`. See [ADR 0042](decisions/0042-methodology-skill-and-routine-adapter.md), [context budgets](CONTEXT_BUDGETS.md) and [TASK-053](agents/TASKS.md#task-053--r5-skills-consolidation-and-profile-migration). | `DONE` (PR #58, `fe1e6b5`) |
| R6 | Integrated validation, including the default profile. Windows defects fixed, coordinated installer (`--tool-profile`, `bugatlas profile`), installed-package validation by SHA. See [ADR 0043](decisions/0043-r6-validation-and-default-profile-hold.md), [evaluation](../evaluation/phase-r6/README.md) and [TASK-054](agents/TASKS.md#task-054--r6-integrated-validation-and-windows-compatibility). | `DONE` technically (PR #59, `069ed10`); default stays `legacy`; ADR 0042 item 4 (real-agent acceptance) blocked, not passed ([PR #59](https://github.com/DouglasScholl/BugAtlas/pull/59), evidence in draft [PR #60](https://github.com/DouglasScholl/BugAtlas/pull/60)). R7 is suspended (formal start waits for item 4; no pilot has run). |
| R7 | — | Suspended: formal start waits for ADR 0042 gate item 4 (see [TASK-054](agents/TASKS.md#task-054--r6-integrated-validation-and-windows-compatibility)). Preflight only, no pilot has run. |

D13 remains pending until comparative acceptance preparation.


## Simplification proposal

[S1](decisions/0044-simplification-s1.md) is a design review. The proposed sequence addresses context compatibility and registration capacity before an opt-in contract experiment. R6 remains blocked and R7 suspended.
