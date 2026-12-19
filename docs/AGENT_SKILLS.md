# Phase 05 agent skills

The suite supplies methodology for functional QA. The agent owns the charter, evidence and tool decisions. BugAtlas reads knowledge and Playwright MCP handles authorized browser interaction. The host makes each capability available independently. The six skill directories under [skills](../skills/README.md) contain `SKILL.md` and their own `references/` or `assets/`. The development CLI validates these source files independently of host installation.

| Reference reviewed | Principle used |
| --- | --- |
| [Agent Skills specification](https://agentskills.io/specification) and [reference repository](https://github.com/agentskills/agentskills) | Portable frontmatter and directory naming. Load descriptions for discovery, instructions at activation and smaller files only when needed. |
| [Superpowers](https://github.com/obra/superpowers) | Compose focused procedures and make significant transitions explicit. Here, scope, evidence and stopping are the gates. |
| [Anthropic Skills](https://github.com/anthropics/skills) and [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) | Evaluate activation and execution separately, include realistic non-activation cases, and compare behavior using reviewed outputs. |
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) | Prefer structured snapshots and live tool schemas, with browser state in the browser connection. |
| [MCP specification](https://modelcontextprotocol.io/specification/2025-11-25) | Discover typed tool contracts and keep the host in charge of permissions and tool calls. This is the version negotiated by the locked BugAtlas SDK. |

Skill and fixture text was authored for BugAtlas. Upstream projects informed architecture and evaluation. The official reference validator was run separately against the six published-format directories, while the BugAtlas validator also checks the local distribution, names, links and required files.

## Skill responsibilities and current workflow

| Skill | Main responsibility | Handoff |
| --- | --- | --- |
| exploratory-testing | Orchestrate scope, budgets, strategic observability checkpoints, adaptive experiments, and session closeout | Current objective, observations, outcomes, gaps and checkpoint |
| context-analysis | Capture structured observations and grounded functional relationships, including available runtime signals | Compact provenance-aware batch, signal limits and unknowns |
| bug-discovery | Evaluate and select diverse grounded candidates, using technical anomalies as leads | Falsifiable experiment, oracle and rationale |
| edge-case-analysis | Choose bounded input, state and operation variations | Controlled comparison and exact conditions |
| bug-investigation | Correlate technical signals, reproduce suspicious behavior, and validate an oracle | Classification and traceable evidence |
| bug-reporting | Record accurate outcomes, sanitized technical evidence, and finalize | Findings, unresolved items and coverage limits |

The [runtime observability reference](../skills/context-analysis/references/runtime-observability.md) documents live capability discovery, three complementary evidence layers, contextual signal interpretation, compact sanitized evidence and safe fallbacks. The reference is loaded from context-analysis on demand; primary skill instructions remain concise. Existing observation provenance and outcome evidence contracts are reused without a typed runtime-event schema.

The recommended persistent-session sequence is `start_exploration` → observe through authorized host tools → `explore_next` → focused experiments → batched `record_outcomes` → `finish_exploration`. Observe first, submit meaningful batches, and request only the candidate detail or report pages needed for a decision. Use low-level MCP tools for a specific need the high-level workflow does not cover. No agent needs every skill or every available tool.

`explore_next` can register and start eligible investigations even when no observation
batch is supplied. Keep its compatible default when that transition is intended; set
`register_candidates: false` for recommendation/detail calls without investigation
registration. Omitted and null observations both skip only observation persistence.

Establish authorized target, operations, data, exclusions and stop conditions. Separate browser-interaction budget, BugAtlas administrative calls and estimated effort units. Normal synthetic create/edit/form submission/simulated workflow transitions are permitted in a disposable test environment when explicitly authorized; this does not authorize deletion, real external effects or controlled interruption.

Keep observations, stated requirements, inferences, hypotheses, unknowns and exclusions distinct. Test business invariants only when their rules are observed or stated. A successful basic operation supplies context, not closure. Passing one value covers only that executed condition. Adapt after results, preserve suspicious reproduction capacity, and report independent coverage dimensions with their limits. Zero confirmed defects is valid.

## Example A — Full helpdesk exploration

**Illustrative.** A fictional staging site is authorized for synthetic ticket creation, edit and reopen. The product note says category and subcategory must form a valid pair and completed edits persist. The agent calls `start_exploration` with this explicit scope, exclusions, objective, and interaction/effort budgets, plus the observed form and product note. A compact observation batch relates the controlling category to the subcategory selector and separates the stated save constraint from observed behavior.

The agent uses `explore_next` to request a short grounded plan. A clean valid creation has already passed, so it chooses one meaningful category-change comparison while holding the ticket and other fields constant. It uses an authorized browser snapshot and interaction, then checks the documented completion point and permitted reopen. It batches the exact variation, actual result, evidence handles and new observations with `record_outcomes`. The pass applies only to the tested pair. It then uses `explore_next` with changed context to choose whether another useful condition fits the remaining budget and finishes with `finish_exploration`, retaining the untested legacy-ticket question. No catalog search, candidate detail request or secondary skill is required unless it changes a decision.

## Example B — Focused persistence investigation

**Illustrative.** The user supplies one suspicious symptom and permits one dedicated ticket to be edited and reopened. Activate `bug-investigation`. The fictional QA-17 Save contract requires the new title to persist after the indicator completes. Use the record alias and ordinary reopen operation. Check that the same ticket was reopened and that the completion indicator cleared. If it is a documented delayed view, wait for the documented completion point before comparing. Use `bug-reporting` only after assessing the evidence.

| Investigation record | Example |
| --- | --- |
| ID and target | I-02, edit and reopen synthetic ticket T-12 |
| Hypothesis and oracle | An acknowledged title update is missing on reopen. The fictional QA-17 contract requires the completed save to be durable. |
| Knowledge applied | DATA-001, used to choose a durable read |
| Observations | The same ticket displays the new title after Save and its old title after reopening. The progress indicator had cleared. |
| Outcome | Confirmed defect in this fictional example after two consistent attempts. |
| Evidence | Fictional session record I-02, containing edit, completion and reopen observations for T-12. |
| Follow-up | Determine whether other permitted fields are affected in a separately scoped investigation. |

**Example report.** “Saved ticket title reverts after reopening.” On fictional Helpdesk staging build 0.5, open T-12, replace “Printer setup” with “Printer setup upstairs”, save, wait for completion and reopen T-12. QA-17 expects the new title to persist. The old title appeared on two of two attempts. Severity medium because users may need to repeat or recover title edits, with high confidence for this fixture based on repeated direct observations. I-02 is the illustrative evidence reference. Other records and fields were outside the checked scope. [JSON report example](../examples/skill-bug-report.json) · [Markdown template](../skills/bug-reporting/assets/bug-report.md)

## Example C — Plan without a browser

**Illustrative.** The user supplies a fictional reimbursement workflow note and requests a plan, but no browser is available. The agent records the supplied draft, pending and reimbursed states with their source and marks refresh timing and role requirements unknown. If a persistent BugAtlas session is useful, it can submit the observations and use `explore_next`; it must not claim browser execution. The plan can identify one authorized state transition and a detail-to-list comparison after a documented refresh point becomes available. If BugAtlas is unavailable, the same bounded plan can be produced from supplied context. No hidden rules or evidence are invented.

All examples use fictional application data and outcomes. They are instructional examples, not behavioral evaluation runs.

## Phase 09.4.6.6 — Observation-driven refactor

The six entry points now divide responsibility: context analysis reports provenance-aware observations; exploratory testing orchestrates the adaptive four-tool workflow and separate budgets; bug discovery evaluates candidates; edge-case analysis plans bounded variation; investigation validates oracles and reproduction; reporting batches outcomes and finalizes coverage accurately. Companion skills and tools are optional. Instructions that overlap on scope and evidence refer to the same shared constraints; each skill owns its task-specific decision and handoff.

Procedures and examples are in 21 progressive-disclosure reference files (60,136 bytes total). The compact primary instruction sizes below include frontmatter and line endings. Sizes are UTF-8 source measurements, not model-token estimates. Packaged resources are synchronized copies; the prior Phase 05 table below is retained as a historical delivery snapshot.

| Skill | Lines | Bytes |
| --- | ---: | ---: |
| exploratory-testing | 24 | 3,894 |
| context-analysis | 18 | 1,927 |
| bug-discovery | 18 | 2,143 |
| edge-case-analysis | 18 | 1,808 |
| bug-investigation | 18 | 1,984 |
| bug-reporting | 18 | 1,771 |
| **Total** | **114** | **13,527** |

The runtime observability reference is 6,448 UTF-8 bytes. Two compact, fictional examples using existing record shapes serialize to 238 bytes for one observation with two sanitized evidence handles, and 172 bytes for one outcome evidence item. These are illustrative JSON byte counts, not observed agent payloads or token measurements. The 51-scenario fixture is 67,578 bytes; its report remains `not_evaluated` apart from inapplicable rows.

Agent Skills have no separate numeric content-version field. Pin this revision by its Git commit SHA in an operator record: the IMP-028 skill content is at `059c021` (combined PR head `2ad7276`). The catalog taxonomy/content version remains `1.0.0`; the new RECOV-009, RECOV-010 and HEUR-026 entries each declare content version `1.0.0` in commit `7a426df`.

The structural evaluation suite now has 51 fictional scenarios and 11 rubric dimensions, including independent cases for HTTP 500/422/200 application failure, contradictory success, relevant and historical exceptions, polling and duplicate effects, cancellation, recovery, unavailable tools, redaction and zero-defect reporting. The checked-in report contains only pending or inapplicable rows; no autonomous agent run was performed, and behavioral results remain **not evaluated**. Source and packaged skill/fixture equality is a required package check.

Browser launch mode remains a host/Playwright MCP configuration choice. None of the reviewed BugAtlas setup guidance sets a headless launch flag; pilot execution traces were not available to establish the reported visibility difference. The cause remains unresolved. A headed session and desktop/display are a supported host-side option where that host and Playwright MCP version permit it; BugAtlas adds no browser integration.

## Context measurements

The following table is the original Phase 05 delivery snapshot and is not the current instruction size. UTF-8 sizes include frontmatter and LF newlines. The measurements exclude client prompts, protocol envelopes, tool schemas, browser observations and tokenization.

| Skill | Lines | Bytes |
| --- | ---: | ---: |
| exploratory-testing | 19 | 3,422 |
| context-analysis | 15 | 1,757 |
| bug-discovery | 16 | 2,104 |
| edge-case-analysis | 15 | 1,799 |
| bug-investigation | 16 | 2,265 |
| bug-reporting | 15 | 1,763 |
| Total primary instructions | 96 | 13,110 |

The 11 references total 17,119 bytes with a median of 1,520 bytes. The four template and schema assets total 4,312 bytes. An illustrative initial discovery load uses 14,296 bytes for the three primary files (exploration, context and discovery), the charter, the context model, the browser inspection guide and the BugAtlas MCP mapping. A focused investigation with its oracle reference uses 4,040 bytes. These are sums of selected source files. Actual context usage depends on host behavior and tool output.

| Skill | Reference | Bytes |
| --- | --- | ---: |
| exploratory-testing | `agent-workflow.md` | 6,667 |
| bug-discovery | `bugatlas-mcp.md` | 4,950 |
| bug-discovery | `candidate-selection.md` | 2,223 |
| bug-discovery | `risk-prioritization.md` | 1,336 |
| bug-investigation | `evidence-standards.md` | 1,260 |
| bug-investigation | `oracle-and-reproduction.md` | 3,116 |
| bug-investigation | `test-oracles.md` | 1,775 |
| bug-reporting | `outcomes-and-finalization.md` | 3,826 |
| context-analysis | `context-model.md` | 2,373 |
| context-analysis | `observations.md` | 2,632 |
| context-analysis | `playwright-inspection.md` | 2,163 |
| context-analysis | `runtime-observability.md` | 6,448 |
| edge-case-analysis | `exploration-dimensions.md` | 1,261 |
| edge-case-analysis | `investigation-depth.md` | 972 |
| edge-case-analysis | `reasoning-examples.md` | 1,104 |
| edge-case-analysis | `systematic-variation.md` | 2,579 |
| exploratory-testing | `investigation-depth.md` | 1,656 |
| exploratory-testing | `methodology.md` | 1,775 |
| exploratory-testing | `session-mcp.md` | 7,831 |
| exploratory-testing | `stopping-criteria.md` | 1,516 |
| exploratory-testing | `workflow.md` | 2,673 |

## Verification boundaries

The suite was author-reviewed for activation overlap, provenance, scope, tool fallbacks, durable evidence, stopping, duplicate symptoms and untrusted content. Automated checks verify structure and machine-readable contracts. Independent methodology review, live agent host trials and behavioral comparisons remain pending. The fixture dataset is illustrative and the report contains no reviewed model runs. [Evaluation rubric, scenarios and observed status](../evaluation/skills/README.md)

## Routine profile Skills (R5)

`qa-exploration` teaches the method without naming any tool: functional significance, relationships and invariants, purposeful variation, depth, oracles and evidence, honest outcomes and stopping. `bugatlas-routine` maps it to the five `routine-2` tools. The six Skills above remain the `legacy` profile, unchanged. Choose with `bugatlas skills install --profile`; see the [byte measurements](../evaluation/phase-r5/README.md).

When an operation can change saved state, `qa-exploration` asks the agent to compare the visible result, the operation outcome if the host can show it safely, and a later authorized read. The on-demand note [`functional-observability.md`](../skills/qa-exploration/references/functional-observability.md) covers selective HTTP and console inspection, common status interpretations, correlation limits and sanitization. A status, toast or console line is a lead, not a defect. Missing inspection tools do not stop the exploration. The note is installed with the `routine-3` Skill set. `bugatlas-routine` stays within its 3,000-byte budget and does not carry the observability procedure.

## Agent autonomy in the routine Skills

The agent leads the exploration. `qa-exploration` ("Your judgment leads") asks it to build a working model, form its own hypotheses, weigh rival explanations, predict results and follow informative surprises, treating any suggestion, ranking or checklist as optional input. It still works alone, with only a browser tool. `bugatlas-routine` states that area ranks, offers and follow-ups are suggestions, not tasks; that `explore_next` with `limit: 0` saves observations without offers; that an own test is recorded as a `discovery` without a candidate ID; and that unexecuted offers are not gaps. Limits, vetoes, budget and evidence rules apply unchanged to every test. [`own-tests.md`](../skills/bugatlas-routine/references/own-tests.md) holds short fictional examples: a useful offer, an own hypothesis, a deferral, a surprise followed without new offers, a priority change and a close with offers left unexecuted.

Two short examples of the intended use:

- **Own hypothesis first.** After renaming a record, the agent expects every view of it to show the new name. It saves the rename and the reloaded list (`limit: 0`), compares them and records the result as a `discovery`. No offer was needed.
- **Complementary contribution.** The agent is checking a rename; an offer suggests repeating it with a trailing space. The agent adds that variation to its own check and reports the origin as *complemented*. If it runs the offered check itself, it records the offer's `candidate`.

- **Contextual look (TASK-078).** Once a feature's facts are saved, the agent uses that save with `limit: 1` even though it already knows its next test; a suggestion matters most when it names what the agent had not considered. It asks again on a new requirement, relation, surprise or area and before closing with budget left, not on a fixed count. `limit: 0` keeps a save silent while it deepens. Asking and running are separate choices: an unused suggestion is not work. [`own-tests.md`](../skills/bugatlas-routine/references/own-tests.md) shows a hybrid session.

### Updating a checkout installation

Skills copied by hand from a checkout do not update themselves. After `git pull`, reinstall the routine Skills with `uv run --locked bugatlas skills install --client <client> --profile routine-3 --destination <skills dir>` (owned, unedited copies are replaced; edited ones are preserved and reported), or copy `skills/qa-exploration` and `skills/bugatlas-routine` over their owned counterparts after reviewing the diff. Restart the client so it reloads both the Skills and the MCP server. `uv run --locked bugatlas skills validate --skill <skills dir>/bugatlas-routine` (and the same for `qa-exploration`) checks each copy.

Whether these instructions change what real agents do is not yet measured; see [the autonomy evaluation plan](../evaluation/phase-autonomy/README.md) and [the contribution plan](../evaluation/phase-contribution/README.md) (Pilot 07).
