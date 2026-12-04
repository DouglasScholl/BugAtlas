# BugAtlas

<p align="center">English · <a href="README.pt-BR.md">Português (Brasil)</a></p>

**Give AI agents the instincts of a QA engineer.**

BugAtlas helps AI agents plan and document exploratory software testing. It combines a reviewed-as-needed catalog of defect patterns and testing heuristics with contextual search, bounded hypothesis generation, portable Agent Skills, MCP tools, and recoverable session records. An agent uses a separate browser tool such as Playwright MCP to interact with an authorized application.

## Why BugAtlas?

Browser agents can follow a happy path while missing boundary values, state changes, data persistence issues, and interactions between features. BugAtlas gives an agent structured questions to investigate, reminds it to use product rules as test oracles, and keeps observations and hypotheses distinct. The human tester defines the scope and remains responsible for access, test data, and decisions about findings.

## Features

- 100 defect patterns across 12 categories and 25 reusable testing heuristics.
- Contextual search over structured facets and free-text queries, with explainable results.
- Bounded hypothesis generation from authored combinations and supplied application context.
- Six portable Agent Skills for exploration, context analysis, discovery, edge cases, investigation, and reporting.
- Local MCP tools for catalog access, search, hypothesis generation, and persistent sessions.
- Separate SQLite files for a rebuildable knowledge index and durable session history.
- Local-first operation; no BugAtlas account or model-provider key is required by the package.

## Quick Start

BugAtlas is currently distributed through its **private GitHub repository**. You need repository access, Git, Python 3.12 or newer, and uv. The commands below check out the source and validate the catalog:

```sh
git clone https://github.com/DouglasScholl/BugAtlas.git
cd BugAtlas
uv sync --locked
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas index build
```

Next, configure BugAtlas and Playwright MCP in your agent and start an authorized session. Follow the platform-specific steps in [How to Install](docs/installation.md) and the complete walkthrough in [Getting Started](docs/getting-started.md).

## How to Install

The detailed [installation guide](docs/installation.md) covers Windows, Linux, and macOS; the private checkout; runtime prerequisites; index and session storage; verification; updates; and removal. `uvx` or `pipx` is not the supported quick start: the current private source distribution includes the catalog and skills in the checkout, while the Python wheel alone does not bundle those files. No public package registry installation is offered.

## Configure an Agent

BugAtlas communicates over local MCP STDIO. Playwright MCP is a separate optional server that supplies browser controls. Copy the complete `skills/` folders for the host to discover BugAtlas's workflow guidance.

- [OpenAI Codex](docs/agents/codex.md) — recommended first setup.
- [Claude Code](docs/agents/claude-code.md)
- [Cursor](docs/agents/cursor.md)
- [Generic MCP-compatible clients](docs/agents/generic-mcp.md)
- [All client guides and verification status](docs/agents/README.md)

These guides distinguish the MCP SDK smoke-tested protocol from client integrations that are documented but have not yet been exercised in their host applications.

## First Exploratory Testing Session

Use the [Getting Started tutorial](docs/getting-started.md) to set an authorized scope, map the application, retrieve defect patterns, generate hypotheses, investigate through Playwright, record evidence, review coverage, and create a report. It also explains how to resume an interrupted session. Beginners can start with the [prompt cookbook](docs/prompt-cookbook.md).

For a controlled demo, see the separate [Almost Works guide](docs/almost-works.md). It uses the application's default Blind Mode and does not include challenge answers or hidden evaluation material.

## Architecture

```mermaid
flowchart LR
    Skills["BugAtlas Agent Skills"] --> Agent["AI agent"]
    Agent <-->|"MCP: knowledge, hypotheses, session records"| BA["BugAtlas MCP"]
    BA --> Engine["Catalog, retrieval, hypothesis and session services"]
    Catalog["Versioned YAML catalog"] --> Engine
    Agent <-->|"Authorized browser actions and observations"| PW["Playwright MCP (optional)"]
    PW --> App["Application under test"]
    Engine --> Index["Derived SQLite index"]
    Engine --> Sessions["Session SQLite database"]
```

The Python package validates YAML and provides CLI, retrieval, hypothesis, and MCP services. MCP STDIO starts with the working directory set to the BugAtlas checkout so the source catalog resolves correctly. The derived index rebuilds from that catalog; the session store is created on first use. See [Architecture](docs/ARCHITECTURE.md), [MCP contracts](docs/MCP.md), [Knowledge catalog](knowledge/README.md), and [Sessions](docs/SESSIONS.md).

## Agent Skills and MCP Capabilities

Skills describe how an agent can use BugAtlas; they do not automate browser actions on their own. The MCP server exposes read-only catalog and search tools, bounded hypothesis tools, and session tools for charter, investigation, finding, coverage, checkpoint, and report operations. See the [skill inventory](skills/README.md) and [MCP tool contracts](docs/MCP.md).

## Practical Examples

- Fictional helpdesk context and catalog query: [`examples/contexts/helpdesk.yaml`](examples/contexts/helpdesk.yaml)
- Bounded hypothesis request: [`examples/hypotheses/filter-update.yaml`](examples/hypotheses/filter-update.yaml)
- Session charter fixture: [`examples/sessions/helpdesk.json`](examples/sessions/helpdesk.json)
- Complete illustrative workflow: [Agent Skills guide](docs/AGENT_SKILLS.md)

Examples are teaching fixtures, not evidence of a live application defect.

## Documentation

- [How to Install](docs/installation.md) · [Getting Started](docs/getting-started.md) · [Prompt Cookbook](docs/prompt-cookbook.md)
- [Agent integration guides](docs/agents/README.md) · [Almost Works demo](docs/almost-works.md) · [Troubleshooting](docs/troubleshooting.md)
- [Exploratory testing](docs/EXPLORATORY_TESTING.md) · [MCP](docs/MCP.md) · [Agent Skills](docs/AGENT_SKILLS.md) · [Sessions](docs/SESSIONS.md)
- [Retrieval evaluation](docs/RETRIEVAL_EVALUATION.md) · [Hypothesis evaluation](evaluation/hypotheses/README.md) · [Session evaluation](evaluation/sessions/README.md)
- [Project state](docs/PROJECT_STATE.md) · [Roadmap](docs/ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## Evaluation and Benchmarks

The repository contains offline retrieval, hypothesis, session, and skill fixtures with reproducible validation commands. These are implementation checks and authored evaluation cases; they are not a public benchmark of agent effectiveness. Human review of the catalog and live comparisons across agent clients remain open. See [evaluation notes](docs/RETRIEVAL_EVALUATION.md) and [benchmark status](benchmarks/README.md).

## Contributing

BugAtlas is in development and its GitHub repository is private. Read [Contributing](CONTRIBUTING.md), [AGENTS.md](AGENTS.md), and the current [project state](docs/PROJECT_STATE.md) before proposing changes. Use authorized test systems, synthetic data, and evidence-based reports.

## License

The repository currently includes the [MIT License](LICENSE). Repository access is private; no public release or package-registry distribution is implied.
