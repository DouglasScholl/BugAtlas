<p align="center"><img src="assets/brand/readme-banner.png" alt="BugAtlas — Give AI agents the instincts of a QA engineer" width="100%"></p>

# BugAtlas

<p align="center">English · <a href="README.pt-BR.md">Português (Brasil)</a></p>

**Give AI agents the instincts of a QA engineer.**

BugAtlas is an open-source knowledge engine for AI-powered exploratory software testing. It combines defect patterns, testing heuristics, contextual search, bounded hypothesis generation, portable Agent Skills, MCP tools, and recoverable session records. Browser automation supplies actions; BugAtlas supplies exploratory intelligence, and the agent coordinates both.

<p align="center">
<a href="https://github.com/DouglasScholl/BugAtlas/actions/workflows/python.yml"><img alt="Python CI" src="https://github.com/DouglasScholl/BugAtlas/actions/workflows/python.yml/badge.svg?branch=main"></a>
<a href="https://github.com/DouglasScholl/BugAtlas/actions/workflows/validate-template.yml"><img alt="Structure checks" src="https://github.com/DouglasScholl/BugAtlas/actions/workflows/validate-template.yml/badge.svg?branch=main"></a>
<a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-55D6BE.svg"></a>
<a href="https://python.org"><img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-102338.svg"></a>
</p>

## Why BugAtlas?

Browser agents can follow a happy path while missing boundary values, state changes, data persistence issues, and interactions between features. BugAtlas gives an agent structured questions to investigate, reminds it to use product rules as test oracles, and keeps observations and hypotheses distinct. The human tester defines the scope and remains responsible for access, test data, and decisions about findings.


## Quick Start

BugAtlas is distributed privately and ships its own runtime: no Python, Git or uv needed.
From the private release page, download and run:

- **Windows:** `BugAtlas-Setup.exe`
- **Linux:** `bugatlas-install.sh` (with the `bugatlas-<version>-linux-x86_64.tar.gz` bundle
  next to it), then `sh bugatlas-install.sh`

Confirm the displayed plan and restart Codex. Later, `bugatlas update`, `bugatlas repair`,
`bugatlas doctor` and `bugatlas uninstall` manage the installation. Then follow the
[Getting Started walkthrough](docs/getting-started.md).


## How to Install

See the [installation guide](docs/INSTALLATION.md) ([Português](docs/INSTALACAO.md)) for
Windows and Linux installation, updating, repairing, uninstalling, migration from older
installations and troubleshooting. Source checkouts, manual wheel installs and building the
installers are in [advanced installation](docs/ADVANCED_INSTALLATION.md).


## Architecture

```mermaid
flowchart LR
    Skills[BugAtlas Agent Skills] --> Agent[AI agent - coordinates decisions]
    Agent <-->|knowledge, hypotheses, session records| MCP[BugAtlas MCP]
    MCP --> Catalog[Knowledge catalog - patterns, heuristics, rules]
    Catalog --> Retrieval[Retrieval engine - contextual matches]
    Catalog --> Heuristics[Heuristic engine - bounded hypotheses]
    MCP <--> Retrieval
    MCP <--> Heuristics
    MCP <--> Sessions[Session and coverage management]
    Sessions -. uses when available .-> Retrieval
    Sessions -. uses when available .-> Heuristics
    Agent <-->|authorized browser actions and observations| PW[Playwright MCP - browser automation]
    PW <--> AUT[Application under test]
```

The Python package validates YAML and provides CLI, retrieval, hypothesis, and MCP services. MCP STDIO starts with the working directory set to the BugAtlas checkout so the source catalog resolves correctly. The derived index rebuilds from that catalog; the session store is created on first use. See [Architecture](docs/ARCHITECTURE.md), [MCP contracts](docs/MCP.md), [Knowledge catalog](knowledge/README.md), and [Sessions](docs/SESSIONS.md).


### Install

The installers set up BugAtlas, its six Agent Skills and the Codex MCP entry; see the
[installation guide](docs/INSTALLATION.md). No public package is published.

The catalog has 130 defect patterns across 12 categories, 24 reusable testing heuristics, 32 combination rules and 92 domain rules. The catalog records applicability, expected behavior, observations, test oracles, uncertainty, evidence and false positives. Its versioned YAML is validated with Pydantic and checked for taxonomy and cross-reference consistency. Entries are marked for independent human QA review. [Catalog guide](knowledge/README.md)

## Features

- 130 defect patterns across 12 categories, 24 reusable testing heuristics, 32 combination rules and 92 domain rules.
- Contextual search over structured facets and free-text queries, with explainable results.
- Bounded hypothesis generation from authored combinations and supplied application context.
- Six portable Agent Skills for exploration, context analysis, discovery, edge cases, investigation, and reporting.
- Local MCP tools for catalog access, search, hypothesis generation, and persistent sessions.
- Separate SQLite files for a rebuildable knowledge index and durable session history.
- Local-first operation; no BugAtlas account or model-provider key is required by the package.


## Agent Skills and MCP

BugAtlas communicates over local MCP STDIO. Playwright MCP is a separate optional server that supplies browser controls. Install the Skills with `bugatlas skills install`, using the profile that matches the server; each guide shows the pair.

- [OpenAI Codex](docs/agents/codex.md) — recommended first setup.
- [Claude Code](docs/agents/claude-code.md)
- [Cursor](docs/agents/cursor.md)
- [Generic MCP-compatible clients](docs/agents/generic-mcp.md)
- [All client guides and verification status](docs/agents/README.md)

These guides distinguish the MCP SDK smoke-tested protocol from client integrations that are documented but have not yet been exercised in their host applications.


## Practical Usage

Use the [Getting Started tutorial](docs/getting-started.md) to set an authorized scope, map the application, retrieve defect patterns, generate hypotheses, investigate through Playwright, record evidence, review coverage, and create a report. It also explains how to resume an interrupted session. Beginners can start with the [prompt cookbook](docs/prompt-cookbook.md).

For a controlled demo, see the separate [Almost Works guide](docs/almost-works.md). It uses the application's default Blind Mode and does not include challenge answers or hidden evaluation material.


## Practical Examples

- Fictional helpdesk context and catalog query: [`examples/contexts/helpdesk.yaml`](examples/contexts/helpdesk.yaml)
- Bounded hypothesis request: [`examples/hypotheses/filter-update.yaml`](examples/hypotheses/filter-update.yaml)
- Session charter fixture: [`examples/sessions/helpdesk.json`](examples/sessions/helpdesk.json)
- Complete illustrative workflow: [Agent Skills guide](docs/AGENT_SKILLS.md)

Examples are teaching fixtures, not evidence of a live application defect.


## Demonstration: exploratory workflow

This sequence is **illustrative**, not one captured browser run. The sanitized MCP and session fixtures use fictional context and do not report a discovered application defect.

1. Identify a fictional helpdesk form and update operation.
2. Retrieve patterns: the executed MCP fixture returned `DATA-005` (draft restore across records) among ranked results.
3. Generate bounded hypotheses with the contextual engine.
4. Investigate with authorized steps and Playwright MCP when browser access is available.
5. Record agent-supplied observations separately from confirmed findings.
6. Analyze session coverage against declared opportunities and evidence.
7. Produce a portable report and handoff checkpoint.

### Companion project

[Almost Works](https://github.com/DouglasScholl/almost-works) is an independent, intentionally defective application and a recommended demonstration environment. Its behavior is separate from BugAtlas's knowledge catalog and tools; the repositories have no runtime dependency on each other. It remains private under its own repository permissions. BugAtlas provides QA knowledge; Almost Works provides application behavior.

The [captured MCP exchange](evaluation/mcp-stdio.json) and [executed fictional session transfer](evaluation/sessions/stdio-demo.json) are separate demonstrations. See [demo notes](docs/DEMO.md) for what they verify.


## Evaluation and Benchmarks

The repository contains offline retrieval, hypothesis, session, and skill fixtures with reproducible validation commands. These are implementation checks and authored evaluation cases; they are not a public benchmark of agent effectiveness. Human review of the catalog and live comparisons across agent clients remain open. See [evaluation notes](docs/RETRIEVAL_EVALUATION.md) and [benchmark status](benchmarks/README.md).


## Documentation

- [Installation](docs/INSTALLATION.md) · [Getting Started](docs/getting-started.md) · [Prompt Cookbook](docs/prompt-cookbook.md)
- [Agent integration guides](docs/agents/README.md) · [Almost Works demo](docs/almost-works.md) · [Troubleshooting](docs/troubleshooting.md)
- [Exploratory testing](docs/EXPLORATORY_TESTING.md) · [MCP](docs/MCP.md) · [Agent Skills](docs/AGENT_SKILLS.md) · [Sessions](docs/SESSIONS.md)
- [Retrieval evaluation](docs/RETRIEVAL_EVALUATION.md) · [Hypothesis evaluation](evaluation/hypotheses/README.md) · [Session evaluation](evaluation/sessions/README.md)
- [TASK-080 catalog decisions](docs/KNOWLEDGE_TASK_080.md) · [TASK-080B review](docs/TASK_080B_REVIEW.md) · [Pilot 07 preparation](docs/PILOT_07_PREPARATION.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
- [GitHub settings and social preview steps](docs/GITHUB_SETTINGS.md) · [Demonstration evidence notes](docs/DEMO.md)


## Contributing

QA professionals can propose knowledge without writing Python using the [knowledge contribution form](.github/ISSUE_TEMPLATE/knowledge.yml). Report software issues with the [defect form](.github/ISSUE_TEMPLATE/bug.yml) or propose a feature with the [feature form](.github/ISSUE_TEMPLATE/feature.yml). Skill and evaluation scenario contributions are also welcome. Read [Contributing](CONTRIBUTING.md). Use authorized test systems, synthetic data, and evidence-based reports.


## License

The repository currently includes the [MIT License](LICENSE). Repository access is private; no public release or package-registry distribution is implied.
