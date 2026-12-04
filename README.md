<p align="center"><img src="assets/brand/readme-banner.png" alt="BugAtlas — Give AI agents the instincts of a QA engineer" width="100%"></p>
<h1 align="center">BugAtlas</h1>
<p align="center"><strong>Give AI agents the instincts of a QA engineer.</strong><br>An open-source knowledge engine for AI-powered exploratory software testing.</p>
<p align="center">
<a href="https://github.com/DouglasScholl/BugAtlas/actions/workflows/python.yml"><img alt="Python CI" src="https://github.com/DouglasScholl/BugAtlas/actions/workflows/python.yml/badge.svg?branch=main"></a>
<a href="https://github.com/DouglasScholl/BugAtlas/actions/workflows/validate-template.yml"><img alt="Structure checks" src="https://github.com/DouglasScholl/BugAtlas/actions/workflows/validate-template.yml/badge.svg?branch=main"></a>
<a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-55D6BE.svg"></a>
<a href="https://python.org"><img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-102338.svg"></a>
</p>

AI agents can operate a browser, but browser automation alone does not give them a testing strategy. BugAtlas adds a structured catalog of defect patterns and QA heuristics, contextual retrieval, explainable hypotheses, and session coverage. The agent decides what to investigate; BugAtlas supplies exploratory intelligence; Playwright performs browser actions.

## Quick Start

BugAtlas runs from its private source repository. Install Python 3.12+ and [uv](https://docs.astral.sh/uv/getting-started/installation/), then use an authenticated checkout:

```sh
uv sync --locked
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas knowledge search --context examples/contexts/helpdesk.yaml
```

Start the local MCP server:

```sh
uv run --locked bugatlas mcp serve --transport stdio
```

See the [MCP guide](docs/MCP.md) for configuration. The wheel contains Python code and the CLI; catalog YAML is supplied separately using `--root`.

## How It Works

```mermaid
flowchart LR
    Skills[BugAtlas Agent Skills] --> Agent[AI agent - coordinates decisions]
    Agent <-->|search, hypotheses, session records| MCP[BugAtlas MCP]
    MCP --> Catalog[Knowledge catalog]
    Catalog --> Retrieval[Retrieval engine]
    Catalog --> Heuristics[Heuristic engine]
    MCP <--> Retrieval
    MCP <--> Heuristics
    MCP <--> Sessions[Session and coverage management]
    Sessions -. uses when available .-> Retrieval
    Sessions -. uses when available .-> Heuristics
    Agent <-->|browser actions and observations| PW[Playwright MCP - browser automation]
    PW <--> AUT[Application under test]
```

**BugAtlas provides exploratory intelligence. Playwright provides browser automation. The agent coordinates both.** BugAtlas does not control the browser or decide whether an observation is a defect; the agent uses product-specific oracles and evidence.

## Key Features

- Versioned YAML catalog of defect patterns, QA heuristics, and combination rules, with validation and contribution templates.
- Structured, lexical, and hybrid retrieval with match explanations and related knowledge.
- Bounded contextual hypotheses with source IDs, scope checks, and explicit unknowns.
- Local MCP STDIO tools for knowledge, hypothesis, and session workflows.
- Six portable Agent Skills for context analysis, discovery, exploration, investigation, edge-case analysis, and reporting.
- Persistent local sessions with revisioned investigations, evidence-linked findings, scoped coverage, recommendations, and reports.
- Local-first operation; the core package requires no model-provider API key or hosted BugAtlas service.

## Agent Skills and MCP

Install only the skills that fit your workflow, or use all six. See the [skill catalog and host instructions](skills/README.md). Connect BugAtlas MCP and, separately, an optional Playwright MCP server. The [MCP guide](docs/MCP.md) lists tools, schemas, configuration, and boundaries. Client skill activation and documented Playwright client combinations are not claimed as independently verified here.

## Practical Usage

```sh
uv run --locked bugatlas knowledge search --context examples/contexts/helpdesk.yaml
uv run --locked bugatlas hypotheses generate --context examples/hypotheses/dependent.yaml
```

For an ongoing investigation, see the [session guide](docs/SESSIONS.md). Use only authorized test environments and synthetic or sanitized data.

## Demonstration: exploratory workflow

This workflow is **illustrative**, not a single captured browser run. MCP and session fixtures are real sanitized protocol demonstrations with fictional context. They report no discovered application defect.

1. Identify context: a fictional helpdesk form and update operation.
2. Retrieve patterns: the recorded MCP fixture returned `DATA-005` (draft restore across records) among ranked results.
3. Generate bounded hypotheses with the contextual engine.
4. Investigate using authorized steps and Playwright MCP if browser access is available.
5. Record agent-supplied observations separately from confirmed findings.
6. Analyze session coverage against declared opportunities and evidence.
7. Produce a portable report and handoff checkpoint.

See the [captured MCP exchange](evaluation/mcp-stdio.json), the [session transfer](evaluation/sessions/stdio-demo.json), and [workflow notes](docs/DEMO.md).

## Evaluation and Benchmarks

Evaluation files are reproducible fixtures and measurements, not claims that BugAtlas improves real-world defect discovery. Retrieval and hypothesis results document authored cases, comparisons, limits, and pending human review. The session fixture records an executed two-process MCP recovery. See [retrieval evaluation](docs/RETRIEVAL_EVALUATION.md), [hypothesis evaluation](evaluation/hypotheses/README.md), and [session evaluation](evaluation/sessions/README.md).

A controlled benchmark against an intentionally defective application remains a separate roadmap milestone.

<details>
<summary><strong>Documentation</strong></summary>

- [Architecture](docs/ARCHITECTURE.md)
- [Agent Skills workflow](docs/AGENT_SKILLS.md)
- [MCP interface and configuration](docs/MCP.md)
- [Knowledge catalog](knowledge/README.md)
- [Contextual retrieval](docs/RETRIEVAL.md)
- [Heuristic engine](docs/HEURISTIC_ENGINE.md)
- [Sessions and coverage](docs/SESSIONS.md)
- [Testing](docs/TESTING.md)
- [Project state](docs/PROJECT_STATE.md) · [Roadmap](docs/ROADMAP.md) · [Decisions](docs/decisions/README.md)
- [GitHub settings and manual steps](docs/GITHUB_SETTINGS.md) · [Demonstration notes](docs/DEMO.md)

</details>

## Contributing

QA professionals can propose knowledge without writing Python. Use the forms for a [knowledge contribution](.github/ISSUE_TEMPLATE/knowledge.yml), [defect report](.github/ISSUE_TEMPLATE/bug.yml), or [feature proposal](.github/ISSUE_TEMPLATE/feature.yml). See the [contribution guide](CONTRIBUTING.md). Do not include secrets or personal data.

### Companion demonstration environment

[Almost Works](https://github.com/DouglasScholl/almost-works) is an independent, intentionally defective demo application. It is separate from BugAtlas's knowledge tools; neither repository has a runtime dependency on the other. Access follows the companion repository's visibility and permissions.

## License

BugAtlas is released under the [MIT License](LICENSE). Knowledge entries remain subject to cited sources and [review guidance](docs/KNOWLEDGE_REVIEW.md).
