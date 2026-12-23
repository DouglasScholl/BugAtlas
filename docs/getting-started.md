# Getting Started: Your First Exploratory Session

This walkthrough uses BugAtlas for knowledge and session records and Playwright MCP for browser interaction. It assumes you are authorized to test the named application and have a dedicated test account or synthetic data. Do not use production or real customer data. The agent can perform discovery and recordkeeping through its tools; a human must grant access, define permitted changes, verify the target, and approve side effects.

> This walkthrough uses the `legacy` tools that the installers set up. If you followed the
> [Claude Code](agents/claude-code.md), [Cursor](agents/cursor.md) or
> [generic](agents/generic-mcp.md) guide, you have the `routine-3` pair: sections 3 and
> "Who does what?" apply, and [the routine contract](ROUTINE_MCP_CONTRACT.md) has the tools.

## 1. Install BugAtlas

Run `BugAtlas-Setup.exe` (Windows) or `sh bugatlas-install.sh` (Linux) from the private
release, as described in the [installation guide](INSTALLATION.md). It installs the six
Skills in `~/.agents/skills` and configures Codex. Restart the agent so tools and Skills are
discovered, then run `bugatlas doctor`. Contributors working from a checkout use the
[advanced installation](ADVANCED_INSTALLATION.md).

## 2. Confirm tool access

Ask your agent to list available tools. For a full session you need BugAtlas tools including `get_catalog_info`, `search_bug_patterns`, `search_heuristics`, `generate_test_hypotheses`, `create_test_session`, `manage_investigation`, `record_test_result`, `record_finding`, `get_exploration_coverage`, `get_session_checkpoint`, and `generate_session_report`. For live browser inspection, also check for Playwright MCP tools such as `browser_navigate` and `browser_snapshot`.

BugAtlas's server runs on your computer. It loads and validates the checkout's catalog and rebuilds a missing or stale knowledge index. The separate session store initializes on its first session write. Neither MCP connection grants permission to the application under test.

## 3. Choose and authorize the application

Select a local or test environment that you are allowed to use. Before browser actions, state:

- exact host or URL and environment (for example, a local fixture),
- module and user roles in scope,
- permitted operations and dedicated records,
- exclusions (such as deleting data, sending real messages, payments, production, or other users' accounts),
- how to recognize completion and what evidence may be kept,
- a time or interaction budget and stop conditions.

The human confirms access and scope. The agent should stop when navigation leaves scope or a risky side effect is unclear. Use synthetic accounts and controlled data. BugAtlas session storage is plaintext local SQLite; record sanitized observations and evidence handles, not passwords, cookies, raw logs, or personal data.

## 4. Start a persistent session

The easiest way is to ask the agent to create the session through `create_test_session`. It persists an authorized charter and the initial context, then returns an ID and revision. If your host does not support skill activation, use the explicit prompt in the [Prompt Cookbook](prompt-cookbook.md).

To create a sample session from a checkout in a terminal instead, the project contains a clearly fictional charter:

```sh
uv run --locked bugatlas sessions create --file examples/sessions/helpdesk.json --request-id first-helpdesk-session
```

The CLI prints the generated session ID. That example is a fictional Helpdesk fixture, not authorization to test any real system. Your agent and CLI must point at the same session store to share a record; set `BUGATLAS_SESSION_STORE` consistently if you use a custom path.

## 5. Map the module and retrieve defect patterns

With the target authorized, ask the agent to inspect the relevant pages with Playwright. The agent should summarize observed components, roles, operations, states, dependencies, and unknowns, distinguishing observations from product rules and guesses.

Next the agent can use `search_bug_patterns` with contextual query fields, then inspect promising records with `get_bug_pattern`. For example, the committed fictional Helpdesk context includes forms, dropdowns, tables, workflows, and edit/search operations. In an unfamiliar application, the agent should substitute only facts it actually observed or was given. Retrieval results are prompts for investigation, not proof that a defect exists.

## 6. Generate and prioritize hypotheses

Ask the agent to call `generate_test_hypotheses` using the objective and structured context. The engine returns bounded candidates with source IDs, applicability, constraints, and missing context. Ask for only a few hypotheses within the charter's budget. Select those with a clear product oracle, useful evidence, manageable risk, and different coverage. Hypotheses are possibilities, not findings.

The MCP tools can also be used independently: `search_heuristics` finds general reasoning approaches; `explain_test_hypothesis` reproduces the provenance and oracle for one generated result; `get_combination_rule` reads the authored rule behind a combination.

## 7. Investigate through the browser

The agent should register an authorized opportunity using `manage_investigation`, then perform browser actions with Playwright MCP. Compare observed behavior with a product contract, documented requirement, or another defensible oracle. Do not infer expected behavior from a pattern description alone. Use one dedicated record and make only the changes allowed in the charter.

After the documented save or completion point, record the outcome using `record_test_result`: observations, outcome (including inconclusive or passed), confidence, sanitized evidence references, and interaction count. A possible bug remains a suspicion until the evidence and oracle support a conclusion. The user can stop or refine the charter at any time; scope expansions need fresh authorization.

## 8. Record findings and review coverage

Use `record_finding` for a reportable defect linked to its investigation and evidence. Then call `get_exploration_coverage` and `suggest_next_investigation`. Review what was explored, what remains, and why each gap is out of scope, blocked, deferred, or still worth a test. A green happy path or one defect does not prove the rest of the module is covered.

## 9. Generate the final report

Ask the agent to call `generate_session_report` with an appropriate detail such as `compact`, `detailed`, `defects`, or `handoff`. The report should include scope, environment, tested opportunities, outcomes, oracle and evidence, confirmed versus suspected findings, gaps, limitations, and why exploration stopped. Review and correct the report before sharing it. BugAtlas does not independently verify browser statements.

## 10. Resume after an interruption

Save the session ID in a safe project note. To continue, provide that ID and ask the agent to call `get_test_session` or `get_session_checkpoint` before any browser action. It should read the latest revision, confirm the fixed scope and exclusions, inspect active investigations, and reconcile any work another process recorded. Continue mutations using the returned current revision and a new request ID. If the session is stale or missing, pause and resolve that state before testing.

## Who does what?

| Action | Agent | User |
| --- | --- | --- |
| Validate catalog, search patterns, generate hypotheses | Runs BugAtlas MCP calls | Reviews relevance and selection |
| Navigate and inspect the browser | Uses Playwright within scope | Authorizes target, account, and operations |
| Make test data changes | Only actions in the approved charter | Provides or approves controlled records and side effects |
| Record outcomes and draft a report | Writes session records from supplied observations | Checks factual accuracy and decides what to share |
| Expand target or permissions | Stops and requests clarification | Grants new authorization explicitly |

For a concrete fictional example, see [Almost Works](almost-works.md). For exact prompts, see [Prompt Cookbook](prompt-cookbook.md).
