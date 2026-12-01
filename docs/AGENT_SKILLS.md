# Phase 05 agent skills

The suite supplies methodology for functional QA. The agent owns the charter, evidence and tool decisions. BugAtlas reads knowledge and Playwright MCP handles authorized browser interaction. The host makes each capability available independently. The six skill directories under [skills](../skills/README.md) contain `SKILL.md` and their own `references/` or `assets/`. The development CLI validates these source files independently of host installation. The [decision record](decisions/0007-portable-agent-skills.md) describes the architectural boundary.

| Reference reviewed | Principle used |
| --- | --- |
| [Agent Skills specification](https://agentskills.io/specification) and [reference repository](https://github.com/agentskills/agentskills) | Portable frontmatter and directory naming. Load descriptions for discovery, instructions at activation and smaller files only when needed. |
| [Superpowers](https://github.com/obra/superpowers) | Compose focused procedures and make significant transitions explicit. Here, scope, evidence and stopping are the gates. |
| [Anthropic Skills](https://github.com/anthropics/skills) and [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) | Evaluate activation and execution separately, include realistic non-activation cases, and compare behavior using reviewed outputs. |
| [Playwright MCP](https://github.com/microsoft/playwright-mcp) | Prefer structured snapshots and live tool schemas, with browser state in the browser connection. |
| [MCP specification](https://modelcontextprotocol.io/specification/2025-11-25) | Discover typed tool contracts and keep the host in charge of permissions and tool calls. This is the version negotiated by the locked BugAtlas SDK. |

Skill and fixture text was authored for BugAtlas. Upstream projects informed architecture and evaluation. The official reference validator was run separately against the six published-format directories, while the BugAtlas validator also checks the local distribution, names, links and required files.

## Workflow and tool availability

Establish scope and budget → map context → retrieve relevant knowledge → prioritize hypotheses → investigate against an oracle → review gaps → validate findings → report. Loop back to context or retrieval when a new observation would change a decision. With a narrow request, route directly to the relevant skill and keep essential scope and evidence checks.

| Available tools | Action |
| --- | --- |
| BugAtlas MCP and Playwright MCP | Look up compact knowledge and run authorized functional investigations in the browser. |
| BugAtlas MCP only | Use supplied context to retrieve and plan. State that browser inspection and live verification are pending. |
| Playwright MCP only | Run authorized functional investigations using the methodology. Record the catalog limitation and avoid made-up IDs. |
| Neither | Use the supplied requirements for a scoped charter and test plan. State which facts and evidence remain to be observed. |

Review meaningful gaps in lifecycle, state transitions, feature interactions, boundaries, durable reads, plausible alternatives and relevant knowledge before closing. Assign the important gaps a disposition so readers can see exactly what was covered or deferred. Repeat an investigation only if a changed condition or a reproduction would change the finding. A zero-defect session is a valid outcome. Scope, budget and user direction can end execution before further observations are available. [Closing review](../skills/exploratory-testing/references/methodology.md) · [Stopping criteria](../skills/exploratory-testing/references/stopping-criteria.md)

A finding needs an oracle applicable to the environment, data, role and completion point. Generic patterns suggest questions. Expectations should come from product rules, contracts or demonstrably equivalent behavior. Before confirming, account for the plausible explanations suggested by the evidence. Record repeatability and limits, and keep severity distinct from confidence. [Oracle guidance](../skills/bug-investigation/references/test-oracles.md) · [Evidence standards](../skills/bug-investigation/references/evidence-standards.md)

## Example A — Full helpdesk exploration

**Illustrative.** Assume both MCP tools are available and the example staging site is authorized. The fictional charter starts as follows.

| Charter field | Example |
| --- | --- |
| Objective | Explore ticket creation and editing with a focus on dependent fields and durable saves. |
| Target and scope | Fictional Helpdesk staging, synthetic tester account, one new ticket and one dedicated existing ticket. Create, edit and reopen are authorized. |
| Exclusions | Production, deleting tickets, delivery notifications, customer data and extra records. |
| Tools | Playwright MCP for the UI, BugAtlas MCP for compact knowledge. |
| Context | Category affects subcategory options. The fictional Save contract requires a valid pair and durable edits after the progress indicator clears. Record uncertainty about legacy tickets. |
| Priorities | Create with a valid pair, change the category on the dedicated ticket, then save and reopen to check values. |
| Budget and stop | Up to 15 minutes or 12 interactions. Stop at the earlier limit, on scope exit or when the charter is reasonably addressed. |
| Evidence | Keep fixture aliases and small sanitized notes showing the controlling value, selection and reopened values. Leave test data in the dedicated fixture as authorized. |

The agent selects `exploratory-testing` and `context-analysis`. It verifies the staging origin, then uses `browser_navigate` and `browser_snapshot` to map the form and available operations. With `bug-discovery`, it calls `search_bug_patterns` using `components=["form","dropdown"]`, `operations=["create","update"]`, `domains=["helpdesk"]` and a compact limit of 3. It could fetch the existing `DATA-001` entry with `get_bug_pattern` if partial persistence is relevant. A separate small `search_heuristics` call can inform a comparison when a gap remains. Each lookup is optional and depends on need. [Context query](../skills/context-analysis/references/context-model.md) · [MCP mapping](../skills/bug-discovery/references/bugatlas-mcp.md)

The agent uses the category dependency from `edge-case-analysis` and checks one normal creation and one changed category, each with the documented lifecycle and an authorized reopen. Suppose the category and subcategory both match the save contract. It records those comparisons as passed and closes with zero confirmed defects, noting the unexamined legacy-ticket rules and export outside the charter. Any real summary would name the observed evidence and which stop condition actually applied.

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

**Illustrative.** The user provides a reimbursement workflow note and requests a 20-minute plan for staging. BugAtlas MCP is available and the browser is unavailable. Activate `exploratory-testing`, summarize the supplied draft, pending and reimbursed states with `context-analysis`, then send a small contextual `search_bug_patterns` query with the `workflow` and `data_table` components and the `submit` and `read` operations. Use the results as candidates for an authorized session. Plan one allowed state transition and a detail-to-list comparison after the documented payment-status refresh. The start condition is access to a dedicated test record. Expected values come from the supplied note. Plan to record status, completion signal and an independent read. Close with browser execution pending and with questions about refresh timing and any required role. When BugAtlas is unavailable too, produce the same kind of plan using only the supplied context and methodology.

All three examples use fictional application data and outcomes. No live Helpdesk or reimbursement run was used as Phase 05 evidence.

## Context measurements

The following Phase 05 snapshot records the original delivery. UTF-8 sizes below include frontmatter and LF newlines from the repository files. The file line counts are substantially below the 500-line project ceiling. The measurements exclude client prompts, protocol envelopes, tool schemas, browser observations and tokenization.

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
| bug-discovery | `bugatlas-mcp.md` | 3,395 |
| bug-discovery | `risk-prioritization.md` | 813 |
| bug-investigation | `evidence-standards.md` | 1,260 |
| bug-investigation | `test-oracles.md` | 1,775 |
| context-analysis | `context-model.md` | 1,661 |
| context-analysis | `playwright-inspection.md` | 1,520 |
| edge-case-analysis | `exploration-dimensions.md` | 1,261 |
| edge-case-analysis | `reasoning-examples.md` | 1,104 |
| exploratory-testing | `methodology.md` | 1,775 |
| exploratory-testing | `stopping-criteria.md` | 945 |
| exploratory-testing | `workflow.md` | 1,610 |

## Verification boundaries

The suite was author-reviewed for activation overlap, provenance, scope, tool fallbacks, durable evidence, stopping, duplicate symptoms and untrusted content. Automated checks verify structure and machine-readable contracts. Independent methodology review, live agent host trials and behavioral comparisons remain pending. The fixture dataset is illustrative and the report contains no reviewed model runs. [Evaluation rubric, scenarios and observed status](../evaluation/skills/README.md)
