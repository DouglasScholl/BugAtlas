# Architecture

## Current implementation

The installable package includes the local YAML catalog, combination rules, Agent Skills, CLI,
retrieval engine, MCP server and session services. Contributors edit canonical records in
`knowledge/` and `skills/`; CI verifies their package resource copies remain synchronized.
Catalog loading uses package resource discovery by default and explicit paths for overrides.
The Python loader separates discovery, bounded safe parsing, strict Pydantic contracts and
catalog-wide validation. It exposes an ID-ordered snapshot and field-specific diagnostics.
[Catalog guide](../knowledge/README.md) · [Schemas](../knowledge/schemas/README.md) ·
[Installation and storage](INSTALLATION.md)

`bugatlas.knowledge.load_catalog(Path(...))` takes a knowledge directory and returns the taxonomy and tuples of typed patterns and heuristics. If validation fails it raises `CatalogValidationError` with sorted `CatalogIssue` records. The CLI and the retrieval service call this interface. The retrieval service indexes the validated snapshot by stable IDs and facets in a disposable SQLite FTS5 file. It computes ranking, exclusions, explanations and related knowledge through a typed API. [Retrieval guide](RETRIEVAL.md)

The Phase 05 [Agent Skills](AGENT_SKILLS.md) compose a scoped exploration, retrieval,
investigation and reporting workflow from portable files. The agent maintains temporary
notes and coordinates optional BugAtlas MCP and Playwright MCP connections independently.
The Python CLI validates skill distribution and offline evaluation inputs. The installer
tracks managed file hashes, defaults Codex to its documented user skills directory, and
requires an explicit, previewable migration for recognized legacy copies. Ambiguous or
unrelated directories remain untouched. [ADR 0013](decisions/0013-safe-skill-migration-and-destination-defaults.md)
records this policy.

The Phase 06 [heuristic engine](HEURISTIC_ENGINE.md) validates source YAML rules against the
same catalog and composes hypotheses from normalized context and compatible authored variants.
The agent retains control of investigations. The engine and new MCP tools are stateless.

Phase 09.4.3 refines aliases, contextual ranking, prerequisite disclosure, and effort-aware
recommendations without adding a service dependency. Unknown positive terms remain available
to lexical retrieval with diagnostics; explicit conflicts and exclusions remain controlling.
See [exploratory intelligence](EXPLORATORY_INTELLIGENCE.md) and [ADR 0012](decisions/0012-context-first-exploratory-intelligence.md).

The Phase 07 [session service](SESSIONS.md) persists charters, versioned context and
evidence-linked outcomes in a dedicated SQLite store. It derives coverage and recommendations
from recorded scope and opportunities and uses the retrieval and heuristic engines when available.
IMP-031 adds an optional v1.0 request-recorded authorization manifest to new session headers.
Its digest identifies charter and structured scope content; it does not attest to human consent.
Legacy records without the field remain unverified. Per-target component and condition
discovery are independent, default-off policies bounded by each target's existing operations;
structured exclusions take precedence. Recording an observation never adds authorization
or permits execution. See [session
authorization and compatibility](SESSIONS.md#lifecycle-and-investigation-records) and
[ADR 0023](decisions/0023-authorization-manifest-and-scoped-discovery.md) and
[ADR 0027](decisions/0027-authorized-condition-discovery.md).

The standalone [benchmark evaluator](../benchmark/README.md) imports versioned run and
review records, prepares opaque reviewer bundles, validates human adjudications and
calculates deterministic per-run results. It lives outside the installed `bugatlas`
package and MCP inventory. It consumes the same contract helpers used by the fictional
benchmark fixtures and never makes final defect decisions.

Phase 09.5-P3 adds deterministic cohort aggregation and portable reports to the same
standalone boundary. It validates and recalculates v1.2 results before summarizing,
keeps matched experimental conditions in separate cohorts and excludes incomplete,
failed and invalid runs from primary paired comparisons while retaining their partial
measurements. Phase 09.5-P4 adds a versioned randomized schedule and batch evaluation
entry point that calls the same per-run service. Arm configuration v1.3 records the
agent client and version. JSON, CSV, Markdown and self-contained HTML outputs contain no raw report,
reviewer rationale, reproduction details or frozen truth criteria. [Analytics design and
limits](../benchmark/README.md) · [ADR 0021](decisions/0021-deterministic-benchmark-analytics.md) · [ADR 0022](decisions/0022-benchmark-integration-and-operator-workflow.md)

Phase 09.4.6.2 adds a revisioned observation and relationship extension within that session
store. Agents can progressively record partial facts, requirements, hypotheses, unknowns,
exclusions, input dimensions and cited links. Deterministic discovery only joins explicit
entity identifiers across targets or parent identifiers. The service is reusable without
changing the public MCP inventory. [Schema and semantics](OBSERVATIONS.md) · [ADR 0014](decisions/0014-observation-relationship-engine.md)

Phase 09.4.6.3 composes the existing catalog generator with reusable relationship, invariant
and bounded variation services. A revision-consistent observation snapshot also carries the
fixed session charter and scope. Candidate oracles distinguish stated requirements from
observed and exploratory comparisons; no new MCP tools or browser execution are introduced.
[Planner contract](HYPOTHESIS_PLANNER.md) · [ADR 0015](decisions/0015-invariant-hypothesis-planner.md)

Phase 09.4.6.4 adds `start_exploration`, `explore_next`, `record_outcomes` and
`finish_exploration` as a compact MCP orchestration layer over the existing session,
observation, retrieval, invariant and hypothesis services. It resolves human terminology
and unambiguous target metadata server-side while keeping authorization explicit. Outcome
batches and initial observations reuse transactional session writes. Detailed candidates
and reports remain available by stable ID and pagination; low-level tools stay additive
for specialized control. [Workflow contract and measurements](SIMPLIFIED_MCP_WORKFLOW.md)
· [ADR 0016](decisions/0016-compact-mcp-exploration-orchestration.md)
Phase 09.4.6.5 extends the same candidate planner and four MCP operations with outcome-aware ranking, persisted variation lineage and status accounting, explicit budget semantics, and independent coverage dimensions. It adds no public tool and does not run browser actions. [Adaptive contract and evaluation](HYPOTHESIS_PLANNER.md#adaptive-planning-and-recorded-variation-outcomes-phase-09465) · [ADR 0017](decisions/0017-adaptive-exploration-planning-and-coverage.md)
Phase 09.4.8.4 adds a checkpoint lifecycle assessment and deterministic discovery cues through that existing planner/workflow. `explore_next` exposes bounded stable observation references for cross-batch relationships; the session service still validates IDs and writes atomically. Completion acknowledgment covers known gaps, while undiscovered functionality remains uncertainty rather than a completion blocker. No browser telemetry or new planner is added. [Lifecycle contract](EXPLORATION_LIFECYCLE.md) · [ADR 0024](decisions/0024-exploration-lifecycle-and-discovery.md)

Phase 09.4.8.5 records BugAtlas MCP dispatch metadata in a separate bounded SQLite database and accepts explicitly reported host/agent measurements with provenance. Phase 09.4.10.7 shares summary construction and states in-flight snapshots and response-size limits. It does not observe external browser actions and does not modify session state, authorization, or historical interaction counters. [Telemetry contract](TELEMETRY.md) · [ADR 0025](decisions/0025-local-provenance-aware-telemetry.md) · [ADR 0031](decisions/0031-telemetry-measurement-boundaries.md)

Phase 09.4.10.4 clarifies that `explore_next` is write-capable even without an observation batch because its legacy default can register and start authorized candidates. A typed `register_candidates` flag lets callers request recommendations without that registration. Observation writes remain revision-checked and idempotent; detail retrieval is a separate call; relationship provenance still requires valid evidence or explicit inferred confidence. Later failure diagnostics expose any observation revision already committed. [Contract and measurements](SIMPLIFIED_MCP_WORKFLOW.md#explore_next-invocation-semantics-imp-038) · [ADR 0028](decisions/0028-explore-next-invocation-and-recovery.md)

Phase 09.4.10.5 adds optional `explore_next.discovery` registration for a spontaneous inconsistency. It links saved same-surface observations and evidence handles to a manual-source investigation, validates the current persisted authorization and exclusions, and uses the existing progress, outcome and finding services. No planner hypothesis is fabricated and registration does not confirm a defect. Exact retries return the stored receipt; separate inconsistencies on a shared surface keep separate identities. [Contract and schema measurements](MCP_CONTRACT_REGRESSION_BASELINE.md#phase-094105--imp-037-spontaneous-registration) · [ADR 0029](decisions/0029-spontaneous-investigation-registration.md)
The agent coordinates BugAtlas Skills, BugAtlas MCP and optional Playwright MCP: BugAtlas provides
exploratory intelligence, while Playwright supplies browser automation. Browser interaction remains
outside the BugAtlas runtime. IMP-028 adds progressive skill guidance for passive, strategic
observation of supported browser network and console signals, correlated with visible behavior
and existing functional oracles. It changes no runtime modules, session schema, MCP inventory,
browser integration or external dependency.

## Module boundaries

The catalog, caller-supplied context, retrieval, heuristic engine, MCP, skills, sessions and
package entry points are implemented. User cache and data paths are selected separately for
the host platform. Derived indexes remain disposable; persistent sessions migrate in place.
The roadmap determines when remaining interfaces become part of the package.

| Module | Responsibility and current implementation |
| --- | --- |
| Knowledge Catalog | Load and validate versioned YAML taxonomy, patterns and heuristics. Expose typed records with stable IDs and structured diagnostics. |
| Context Analysis | Represent agent-supplied features, roles, states and constraints as typed application context. Preserve unknowns explicitly. Observation records add progressive evidence and relationships separately from opportunity context. |
| Retrieval Engine | Accept validated context and filters. Index catalog records locally and return ranked matches with reasons, source IDs and stable tie-breaking. |
| Heuristic Engine | Compose bounded authored variants, enforce scope and constraints, rank and diversify hypotheses, and return traceable sources and context. [ADR 0008](decisions/0008-bounded-contextual-hypotheses.md) |
| Session Management | Persist session charters, scope, investigations, outcomes and checkpoints through revisioned SQLite writes. Preserve explicit lifecycle and authorization semantics. [ADR 0009](decisions/0009-durable-exploration-sessions.md) · [ADR 0024](decisions/0024-exploration-lifecycle-and-discovery.md) |
| Telemetry | Record local server-observed MCP dispatch metadata and separately sourced external measurement reports with bounded retention. Shared response summaries state provenance, availability and pre-current-call snapshot semantics; telemetry failures do not alter session transactions or authorization. [ADR 0025](decisions/0025-local-provenance-aware-telemetry.md) · [ADR 0031](decisions/0031-telemetry-measurement-boundaries.md) |
| Coverage Analysis | Compute explicit opportunity and evidence denominators from the latest context and historical investigations. Keep these denominators distinct from product exploration completeness; rank scoped investigations and discovery guidance. |
| Reporting | Convert session observations and findings into structured reports with prerequisites, steps, expected and observed behavior and references to sanitized evidence. |
| MCP Interface | Validate STDIO tool inputs and delegate to retrieval, bounded hypothesis generation and revisioned exploration orchestration. Return schema-backed knowledge results and sanitized tool errors. [MCP guide](MCP.md) |
| Agent Skills | Provide six portable procedures for bounded functional QA and on-demand references. Validate source distributions and offline behavioral evaluation records. [ADR 0007](decisions/0007-portable-agent-skills.md) |
| Benchmark Preparation and Evaluation | Collect authorized run records, keep raw execution and evaluator records in separate access-controlled stores, validate reviewed defect identities, and calculate versioned per-run metrics. The standalone browser accounting proxy is benchmark-only, sits between the MCP host and Playwright STDIO, and is not installed with BugAtlas. The local evaluator is outside the runtime. Agent trials and aggregate/cross-arm analytics require later separate authorization. |

## Data flow

1. Contributors author human-readable YAML. Catalog validation checks schemas, controlled vocabularies and referential integrity before returning the source snapshot. The retrieval phase can then build a local index.
2. An agent supplies application characteristics. Context Analysis validates the input and preserves unknowns for filtering and ranking.
3. Retrieval returns explainable matches. The Heuristic Engine combines compatible dimensions into hypotheses with source IDs.
4. The agent chooses hypotheses and uses Playwright MCP for browser interactions. Session Management records scoped, sanitized outcomes; its observation extension retains richer partial facts and supported functional relationships.
5. Coverage Analysis and Reporting consume session records. The benchmark measures outcomes using pinned fixtures, agent configuration and documented budgets.

## Dependency rules

- Domain contracts stay independent of MCP, browser drivers and AI providers. Application services compose catalog, context, retrieval and session operations. The MCP interface is an adapter over those services.
- Keep interfaces explicit and data local by default. Favor stable identifiers, deterministic validation and reproducible ranking. Rebuild an index from the catalog when needed.
- Keep source knowledge, generated indexes and session evidence distinct. Validate across the boundary, include actionable diagnostics and avoid partially accepting invalid knowledge.
- Skills progressively disclose instructions. Reports distinguish observations from hypotheses and use evidence to support defect claims.
- Keep dependencies minimal and introduce each at the phase that uses it. See the [architecture decisions](decisions/README.md).
