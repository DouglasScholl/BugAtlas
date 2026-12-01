# ADR 0007 — Portable Agent Skills and offline evaluation

- Status — ACCEPTED for implementation, pending integration review
- Date — 2026-12-01

## Context

BugAtlas exposes versioned knowledge through read-only MCP tools. Functional exploratory QA also needs a way to establish scope, build product context, select investigations and verify observations. Agents vary in discovery and may lack either MCP connection. Format validation can catch packaging and contract drift. Evidence from actual runs is needed to assess behavior.

## Decision

Use the open Agent Skills directory format with six independent instruction directories. Use `name` and `description` for portable activation. The host decides when a skill activates. The orchestration skill refers to supporting skills by name and keeps a usable workflow if they are absent. Optional files stay within each skill directory. Copy whole directories to a client-defined discovery path. The Python wheel ships the CLI and the source tree distributes the skills.

Keep scope, evidence thresholds, stop conditions and fallback decisions in the procedures. Use session-local records and controlled functional workflows. BugAtlas MCP and Playwright MCP are independent connections coordinated by the host agent.

Use the existing bounded YAML parser and Pydantic for structured validation. Use `markdown-it-py` for CommonMark link parsing, including reference links, escaped paths and the distinction between instructions and code examples. The lock adds `mdurl` as its small URL dependency. Declare the already locked `jsonschema` explicitly for development tests of report assets and live MCP schemas. The official reference validator checks spec metadata independently. The project additionally verifies required resource files and standalone distribution paths.

Commit behavioral fixtures with explicit 0–2 anchors. Separate structural tests and live MCP contract tests from optional human-reviewed runs. Generate the default report from zero reviewed runs and label its status accordingly.

## Consequences

Independent copies retain their support files and can be verified with the same CLI. Integration tests surface documented MCP tool and argument drift. Optional orchestration behavior depends on host discovery and tool availability. Compare actual agent runs under controlled versions and budgets before making effectiveness claims. Catalog semantic review and human review of workflow changes continue under the existing process.

## Alternatives considered

- One combined skill would load unnecessary methodology for focused requests and make independent installation impractical.
- Client-specific manifests and hooks would tie workflow transitions to separate host interfaces.
- The upstream validation tool verifies spec metadata but does not enforce BugAtlas's distribution inventory or portable local links. It remains an independent spec check.
- Requiring model calls in CI would introduce credentials, cost and run variability. Offline schema and contract tests provide a reproducible quality gate.

[Installation](../../skills/README.md) · [Workflow and design references](../AGENT_SKILLS.md) · [Evaluation](../../evaluation/skills/README.md)
