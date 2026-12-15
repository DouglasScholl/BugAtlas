# Improvement backlog

## Phase 09.4.3

| ID | Finding | Disposition | Follow-up |
| --- | --- | --- | --- |
| IMP-006 | Contextual retrieval relevance | Addressed in the local ranker, alias normalization and contextual fixture evaluation. Existing development-set retrieval scores regressed slightly; labels need independent review. | Review held-out/development judgments and calibrate weights before claiming general relevance gains. |
| IMP-007 | Unknown taxonomy facet normalization | Addressed with common phrase aliases, preserved free text, bounded diagnostics, and suggestion-only handling for ambiguous terms. | Add aliases only when supported by observed application terminology and regression fixtures. |
| IMP-012 | Prioritization of non-obvious investigations | Addressed in all six Skills with investigation depth, feature relationships, grounded prerequisites and adaptive stopping. | Conduct optional human-reviewed agent trials; offline fixture validation is not behavior evidence. |
| IMP-013 | Exploratory budget efficiency | Addressed with effort-aware session recommendation ranking, interaction estimates and short-session planning guidance. | Compare estimates against browser counts only in an authorized later evaluation; BugAtlas does not observe those counts. |

The eight fictional domain-independent intelligence cases are development/held-out
evaluation fixtures, not new catalog rules. See the [evaluation report](EXPLORATORY_INTELLIGENCE.md)
for root-cause evidence, metrics, regressions and limitations.

## Phase 09.4.4

| ID | Finding | Disposition | Follow-up |
| --- | --- | --- | --- |
| IMP-001 | Legacy BugAtlas skills without ownership manifests were rejected as unrelated directories. | Add a signature-based legacy check, explicit migration authorization, dry-run preview, backup and rollback. Ambiguous directories remain untouched. | Confirm the Windows dogfood path on a real legacy copy during independent review. |
| IMP-002 | Codex skill installation required a destination even though its user directory is documented. | Default Codex to `~/.agents/skills`; keep explicit overrides and require explicit destinations for other clients. | Recheck client conventions when client docs or skill discovery changes. |
| IMP-003 | Installer failures did not consistently state the failed operation and safe recovery. | Report resolved destinations, conflict actions, lock/permission guidance, backup status and rollback state. | Validate the advice on Windows permissions and locked-file behavior in hosted CI or supervised use. |
| IMP-004 | Updating a source MCP checkout while its Windows server process was open can lock `bugatlas.exe`. | Document host shutdown, process identification, deliberate PID stop, update, sync, validation and restart. BugAtlas never terminates processes. | Treat errors emitted by `uv` or pip as external package-manager errors. |
| IMP-005 | Onboarding mixed source-checkout, wheel, skills, upgrade and recovery instructions. | Consolidate platform commands in the installation guide; link the README and tutorial to verified CLI flows. | Recheck commands after CLI interface changes and after the Windows package job passes. |

The Windows package failure root cause is confirmed in [Windows CI findings](WINDOWS_CI.md).
The implementation's Linux-local checks do not resolve the blocker: hosted Windows, Linux,
and macOS package checks must pass on the Phase 09.4.4 pull request.

## Phase 09.4.6 follow-up backlog

| ID | Finding | Disposition | Follow-up |
| --- | --- | --- | --- |
| IMP-014 | Exploratory reports need a durable model for partial observations and functional relationships. | Phase 09.4.6.2 introduces persistent provenance-aware observation and relationship records with narrow structured discovery. | Evaluate through human-reviewed fictional scenarios; do not infer effectiveness from structural tests. |
| IMP-015 | Input variation and invariant checks need observed dimensions before they can be grounded. | This phase records supported values, boundaries, equivalence classes and operation sequences. | Design bounded systematic and combinatorial variation with explicit scope and invariant evidence. |
| IMP-016 | Browser observations may omit useful rendered or underlying visibility. | No direct browser integration is added. | Investigate what rendered, network, storage and accessibility evidence existing authorized tools can expose safely. |
| IMP-017 | Synthetic state-changing actions need clearer authorization boundaries. | No synthetic operation is executed by this phase. | Define explicit setup, mutation, cleanup and authorization rules before future recommendations or execution. |

See the [observation schema](OBSERVATIONS.md). The three earlier pilots are descriptive and
do not show comparative effectiveness.

## Phase 09.4.6.7 disposition audit

Statuses below describe the implemented guidance and contracts reviewed during TASK-020.
They do not imply agent performance or defect-discovery improvement. Evidence is in the
[integration report](INTEGRATION_VALIDATION.md), cited tests and earlier linked phase
records.

| ID | Status | Evidence and remaining work |
| --- | --- | --- |
| IMP-001 | partially resolved | Legacy signatures, explicit migration authorization, backups and rollback are implemented and distribution smoke is covered; a real Windows legacy-copy dogfood remains unverified. |
| IMP-002 | resolved | Codex destination defaults and install/validation paths are covered by skill CLI tests and package smoke. Recheck if host conventions change. |
| IMP-003 | partially resolved | Failure messages include operation and recovery guidance; actual Windows permission and locked-file behavior was not exercised locally. |
| IMP-004 | partially resolved | Windows shutdown/update/restart guidance is documented; an actual locked running-server upgrade was not performed. |
| IMP-005 | resolved | `docs/INSTALLATION.md` consolidates source, wheel/sdist, upgrade and client setup; source and archive smoke validate CLI flows. |
| IMP-006 | partially resolved | Context ranking and fixtures exist, but authored judgments include regressions and have not received independent review. |
| IMP-007 | partially resolved | Common aliases and open-vocabulary retention are implemented; no new live application vocabulary or independent terminology review was performed here. |
| IMP-008 | resolved | Controlled MCP schema failures return actionable field diagnostics and no state change; recovery is exercised through STDIO. Original pilot payloads remain unavailable. |
| IMP-009 | resolved | Progressive context writes preserve omitted fields and are covered by service and MCP regression tests. |
| IMP-010 | partially resolved | Coverage-first registration guidance and independent dimensions are tested; browser interactions remain agent-reported and cannot be observed by BugAtlas. |
| IMP-011 | resolved | Current checkpoint/report revisions are compared in STDIO and session integration tests, including restart recovery. |
| IMP-012 | partially resolved | All six skills describe deeper investigation and adaptive stopping; actual model/agent trials remain `not_evaluated`. |
| IMP-013 | partially resolved | Ordinal effort and MCP call efficiency are measured on fictional workflows; no authorized browser call comparison has been run. |
| IMP-014 | partially resolved | Six-domain STDIO runs persist observations and relationships; independent semantic review of scenarios is still needed. |
| IMP-015 | partially resolved | Structured bounded variations, outcomes and coverage persist across runs; product-specific oracle quality is not evaluated by these scripted fixtures. |
| IMP-016 | unresolved | Host-side headed/display guidance is documented, but no pilot traces establish why visibility differed. |
| IMP-017 | partially resolved | Skills require explicit authorization for ordinary synthetic state changes; no model execution assessed whether agents follow that rule. |
| IMP-026 | partially resolved | Variation lineage and completed-work suppression are validated through adaptive STDIO; the fictional ranking evaluation is not independent or behavioral evidence. |

## IMP-028 — Runtime observability and silent failure detection

| Finding | Disposition | Remaining work |
| --- | --- | --- |
| Browser inspection guidance did not explain how to discover and safely correlate request/response and console signals with visible functional results. Existing catalog entries already covered silent partial persistence, retry duplication, transient recovery and repeated-submit effects. | Skills now define three-layer evidence, strategic action checkpoints, contextual error classification, safe reproduction, privacy and explicit unavailable-capability handling. Two distinct resilience patterns cover transport/application mismatch and failure without meaningful completion or feedback; one heuristic guides signal correlation. | Local tests, validators and Linux package smoke pass; hosted checks and independent semantic review remain pending. Agent behavior, defect discovery and token savings remain not_evaluated. Official Playwright MCP docs do not guarantee cancelled/incomplete request fields; the current task host exposed no Playwright MCP tools. |

No runtime, session, observation, MCP or benchmark evaluator schema changes are made. Technical summaries fit existing agent-reported observation and evidence text; a future benchmark may need a typed evidence extension only if analysis requires structured event-level comparison.

## Phase 09.4.10.9B — Independent browser invocation accounting

| Finding | Disposition | Remaining work |
| --- | --- | --- |
| BugAtlas telemetry and agent reports cannot independently count physical browser MCP invocations across Playwright-only, Skills-only and full BugAtlas arms. | TASK-043 adds a standalone transparent STDIO proxy, JSONL event contract, deterministic reconciliation, SDK fixture calibration and Windows-first project-local configuration. It is outside the BugAtlas package and does not change the benchmark's 120-call ceiling. | Fixture calibration passed at exactly four independent invocations. Direct Windows Playwright MCP compatibility, Codex Desktop configuration loading, real-client validation and all other Pilot 05 gates remain pending. See [ADR 0033](decisions/0033-independent-browser-mcp-accounting.md) and [operator guide](../benchmark/browser_accounting/README.md). |

## Phase 09.4.7.2 — MCP contract audit

The findings below are verified against `origin/main` `5566398` using synthetic fixtures
and the official Python MCP SDK over STDIO. They are backlog proposals only; no fix is
implemented in this diagnostic phase. The pilot reports are not original request traces.

| ID | Finding | Proposed direction | Follow-up |
| --- | --- | --- | --- |
| IMP-029 | High-level session start and low-level target IDs have different contracts; cross-field start requirements and sanitizer constraints were not fully represented in the MCP schema. | **Implemented in Phase 09.4.8.3:** conditional start/resume requirements and examples are public; high-level labels and low-level canonical IDs are distinguished; minimal initialization needs no complete product map or internal ID; text constraints are described. | Official-SDK STDIO checks schema/runtime consistency and minimal start/resume. Keep the request envelope and stored IDs compatible; incomplete context remains valid. |
| IMP-030 | Validation recovery omitted regex, length and cross-field guidance; candidate readiness and exact oracle-source recovery were unclear; Playwright artifact paths did not map safely to opaque evidence handles. | **Implemented and locally validated in Phase 09.4.8.3:** actionable redacted diagnostics; lifecycle and outcome eligibility on candidates; exact recorded oracle source in candidate detail; full-digest session-scoped evidence handle helper. | Hosted checks and independent review remain pending. Runtime failures do not claim `state_changed=false` without proof. Handle mapping does not access filesystem or persist raw locators. |
| IMP-031 | Narrative prohibitions and natural-language exclusions are stored but may not match the executable operation allowlist; a new/recovered session cannot prove that prior restrictions were retained. | **Implemented in Phase 09.4.8.2:** canonical structured conflict rejection; explicit resolution for restriction-like narrative; v1.0 request-recorded manifest; default-off per-target component discovery within existing operation scope; specific authorization recovery errors. | Verify compatibility limits and obtain required hosted checks and independent review. Never auto-expand authorization or treat a digest as human approval. |
| IMP-032 | `stop` can mean no actionable registered surface; session completion, registered investigation completion, exploration exhaustion and budget exhaustion are distinct states. | **Implemented in Phase 09.4.8.4:** additive lifecycle assessment, explicit termination reason/uncertainty/gaps, budget status, and explicit acknowledgment of known unresolved work; unknown functionality does not block deliberate completion. | Official-SDK STDIO covers zero opportunities, completed investigations with continuing discovery, unknown/exhausted budget, blocked/deferred work, early completion and acknowledged gaps. |
| IMP-033 | Session interaction counters are agent-reported per investigation; BugAtlas does not directly see Playwright calls, so 23 recorded versus 47 browser calls cannot be reconciled from current data. | Preserve source and missingness for Browser, BugAtlas MCP and investigation interaction counters as separate measurements. | Test omitted versus zero telemetry, call failures/inspections and report aggregation; do not infer external calls. |
| IMP-034 | Coverage and recommendations depend on recorded surfaces and do not enumerate all unknown application functionality. | **Implemented in Phase 09.4.8.4:** integrate deterministic observation/mapping guidance into the existing adaptive planner when authorized context/opportunities are insufficient; expose stable recent observation references for later-batch relationships. | Official-SDK STDIO covers empty/multiple opportunities, incomplete context, scoped new components, unauthorized operations/targets, cross-batch and invalid IDs, idempotency and revision safety. No automatic permission expansion. |

Phase 09.4.8.1 records the audited behavior and separates passing characterizations from
future acceptance criteria in the [MCP contract regression baseline](MCP_CONTRACT_REGRESSION_BASELINE.md).
Phase 09.4.8.3 updates the IMP-029/030 contract and regressions; IMP-031 authorization
guarantees remain as merged in Phase 09.4.8.2. No catalog expansion or planner redesign is
included. Scripted fixture counts are contract measurements, not autonomous-agent results.

Phase 09.4.8.4 implements IMP-032/034 with additive lifecycle fields, bounded discovery
guidance in the existing adaptive workflow, cross-batch observation references and
explicit acknowledgment of known unresolved work. See [lifecycle semantics](EXPLORATION_LIFECYCLE.md).

Priority, modules, compatibility, acceptance criteria and regression requirements are
specified in the [MCP contract audit](MCP_CONTRACT_AUDIT.md#ações-corretivas-propostas-backlog-não-implementação).

## Phase 09.4.10.1 — Pilot 04 retrospective

The read-only audit of Pilot 04 is recorded in the [technical retrospective](PILOT_04_RETROSPECTIVE.md).
It confirms a condition-allowlist mismatch and a missing high-level telemetry summary,
while leaving client schema incompatibility and individual historical `explore_next`
rejections unresolved because their request arguments were not retained. The following
items are new proposals; they do not replace or reopen IMP-029–034.

| ID | Finding | Proposed direction | Priority / dependency |
| --- | --- | --- | --- |
| **IMP-035** | Complex conditional initialization schema may not be represented correctly by the pilot client; four rejected starts have no retained arguments. | **Implemented locally in Phase 09.4.10.2:** use one flat typed request schema with mode descriptions/examples, reference shared sanitized text definitions, and keep mode-specific rejection authoritative at runtime. Official-SDK STDIO and baseline comparisons pass; Codex's actual representation and autonomous reliability remain unverified. | High, first; real-client verification still needs an available, version-pinned client session. |
| **IMP-036** | Empty authorized `conditions` allows only unconditional surfaces, while the recorded condition was outside the list. | **Implemented in Phase 09.4.10.3:** add explicit default-off per-target `discover_conditions`; discovered functional conditions are limited to the already authorized target/components/operations, exclusions win, and observation alone cannot grant permission. Add structured opportunity diagnostics and preserve enabled policy in authorization digests. | Local full validation, official SDK STDIO, temporary SQLite recovery/import/export and compact schema measurement; real Codex and hosted CI remain unverified. |
| **IMP-037** | Observations can record spontaneous behavior without producing an eligible investigation/outcome path. | **Implemented locally in Phase 09.4.10.5:** optional `explore_next.discovery` registers a manual-source investigation only when saved same-surface observations, attached evidence handles, and the persisted authorization policy validate. Registration is not an outcome or finding. | Official SDK STDIO, full regression suite, schema and payload capture, Skills and distribution checks passed locally; hosted CI and independent review pending. |
| **IMP-038** | Relationship-reference rules, candidate detail, null/omitted observations and revision/request-ID combinations are easy to misuse; historical arguments are unavailable. | **Implemented locally in Phase 09.4.10.4:** document invocation effects; opt out of automatic registration; check revision-only requests and relationship references before writes; separate observation writes from candidate detail; report committed revisions on downstream failures. | High; STDIO, temporary SQLite, schema capture and recovery evidence in the IMP-038 baseline. Historical Pilot 04 causes remain unknown. |
| **IMP-039** | Sanitized URL input in `scope.environment` produces a generic validation diagnostic. | **Implemented locally in Phase 09.4.10.6:** shared structured diagnostics distinguish safe validation/domain categories, identify fields and constraints, and guide recovery without echoing rejected input. | Medium; SDK STDIO and synthetic redaction/no-write checks pass locally; hosted CI and independent review pending. |
| **IMP-040** | Finish report omits server telemetry despite persisted events; rejected response byte sizes are unavailable at the dispatch boundary. | **Implemented locally in Phase 09.4.10.7:** share a summary builder across checkpoint/report/finish, state persisted-before-current-call snapshot semantics, and persist safe reasons for unavailable response bytes. Synthetic STDIO and SQLite reconciliation is documented in [telemetry](TELEMETRY.md). | High; parallel to IMP-037. Real host compatibility remains unverified. |
| **IMP-041** | Successful high-level fixture responses total 174,708 serialized bytes; candidate and repeated checkpoint payloads merit paired measurement. | **Implemented locally in Phase 09.4.10.8:** add opt-in compact shortlist projection to the existing `explore_next`, declare omitted fields, keep authorization/lifecycle/budget/oracle/outcome data in the response, and retrieve full detail with the existing stable candidate ID. Standard output remains the default. `finish_exploration` remains complete because safely removing its report context has not shown net journey savings. | Official SDK STDIO paired journeys: a 24-call recovery/outcome journey saves 454 combined measured bytes (0.51%); a shorter 5-call journey saves 58 bytes (0.33%). No extra detail calls. Four input schemas grow 295 bytes to 33,944 total. Full validation and hosted/review status are tracked in TASK-041. |
| **IMP-042** | Client compatibility and integrated behavior remain unverified on the real host. | **Locally validated in Phase 09.4.10.9:** full integrated regression and installed-wheel official-SDK STDIO journeys pass; deliver the Windows Codex procedure, blind prompts, fictional target fixture and readiness ledger. The actual Codex run stopped at the read-only app-server home before MCP initialization. | High, last; actual-client, autonomous workflow and independent browser-counter gates remain pending. Formal benchmark remains NO-GO. |

Acceptance criteria, regression cases and risks for each proposal are specified in the
retrospective roadmap. None authorizes implicit scope expansion or access to ground truth.

## Routine-3 backlog after I2

Non-blocking, not scheduled, none authorizes scope expansion:

- Anchor `invariant` candidates that cite several surfaces, as TASK-064 did for
  relationships.
- List blocked IDs in one response if the output-schema budget grows.
- The follow-up keeps the generic focused procedure; carry the related-surface step
  into it if reviewers find it useful.
- `deferred.unanchored` counts only candidates inside the 20-candidate ranked cap, so it
  reads 0 when 20 or more anchored candidates exist; count them from the uncapped plan.
- Catalog contextualization across targets was delivered in I3/I4.

## Routine-3 backlog after I3/I4

Optional, not scheduled:

- Richer divergence detection (ordering, units, rounding) and per-kind weights in the
  value model; today families reuse existing significance sets.
- Teach the value model to read `value`/`detail` directly instead of family names.
- Surface the observed-fact step in the follow-up procedure.
- I5 stays out of scope.

