# BugAtlas

**Give AI agents the instincts of a QA engineer.**

BugAtlas is an open-source knowledge engine in development for AI-powered exploratory software testing. Agents with browser automation can exercise an application, but they often follow obvious paths and miss defects around boundary values, unusual state transitions and combinations of conditions. BugAtlas will help agents turn application context into exploratory hypotheses they can investigate and document.

## Planned architecture

BugAtlas provides a local knowledge catalog of defect patterns and exploratory heuristics and an explainable contextual retrieval engine. Session context and browser-driven agent workflows remain on the roadmap.

```mermaid
flowchart LR
    Skills["Agent Skills"] --> Agent["AI agent"]
    Agent <-->|"Context, knowledge and evidence"| MCP["BugAtlas MCP interface"]
    MCP <--> Engine["Retrieval, heuristics and session tools"]
    Catalog["Local knowledge catalog"] --> Engine
    Agent <-->|"Browser actions and observations"| Playwright["Playwright MCP"]
    Playwright --> Application["Authorized application under test"]
```

Planned capabilities include heuristic combinations, session tracking, coverage analysis, reproducible evidence reports and a benchmark for comparing agent testing effectiveness. BugAtlas runs locally, with core capabilities independent of model providers and AI service API keys. See the [module boundaries](docs/ARCHITECTURE.md) and [testing methodologies](docs/EXPLORATORY_TESTING.md).

## Current status

### Install

BugAtlas can be installed from a private wheel without cloning the repository. Its MCP server
starts with `bugatlas mcp serve`, discovers its bundled catalog, and initializes local storage
automatically. See the [installation guide](docs/INSTALLATION.md) for private artifacts,
Windows/Codex setup, Agent Skills, diagnostics and upgrade steps. A Brazilian Portuguese guide
is available at [docs/INSTALACAO.md](docs/INSTALACAO.md). No public package is published.

Phase 02 provides 100 original defect patterns across 12 categories and 25 reusable testing heuristics. The catalog records applicability, expected behavior, observations, test oracles, uncertainty, evidence and false positives. Its versioned YAML is validated with Pydantic and checked for taxonomy and cross-reference consistency. All initial entries are marked for independent human QA review. [Catalog guide](knowledge/README.md) · [Project state](docs/PROJECT_STATE.md)

Phase 03 adds structured, lexical and hybrid retrieval, a derived SQLite FTS5 index, contextual explanations and related knowledge lookup. See the [retrieval guide](docs/RETRIEVAL.md) for examples and the [evaluation summary](docs/RETRIEVAL_EVALUATION.md) for measured results.

Phase 04 serves the catalog and retrieval tools over local MCP STDIO. Start with
`uv run --locked bugatlas mcp serve`. The [MCP guide](docs/MCP.md) covers client
configuration, tool contracts and the official SDK demonstration.

Phase 05 adds six portable [Agent Skills](skills/README.md). The catalog supplies patterns
and heuristics, retrieval ranks them for the application context, and BugAtlas MCP delivers
the knowledge. The agent uses the skills to plan bounded functional QA, interpret observations
and report evidence. Optional Playwright MCP supplies browser interaction. See the
[workflow examples](docs/AGENT_SKILLS.md) and [behavioral evaluation fixtures](evaluation/skills/README.md).

Phase 06 adds [contextual hypothesis generation](docs/HEURISTIC_ENGINE.md).
Static pattern retrieval finds descriptions of known failure mechanisms, heuristic retrieval finds
reasoning strategies, and the new engine combines rules and supplied context to propose bounded,
explainable functional investigations. These hypotheses guide QA planning and require separate
product oracles and observed evidence before a defect can be confirmed.

Phase 07 adds [persistent exploration sessions](docs/SESSIONS.md) with revisioned
investigations and findings, scoped coverage, ranked next steps and recoverable handoff
checkpoints. The session database is separate from the derived knowledge index.

The development environment uses Python 3.12+, uv, Pytest with coverage, Ruff, Mypy and GitHub Actions. [Architecture decisions](docs/decisions/README.md)

## Development

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the repository root.

```sh
uv sync --locked
uv run bugatlas knowledge validate
uv run bugatlas knowledge stats
uv run bugatlas index build
uv run bugatlas knowledge search --context examples/contexts/helpdesk.yaml
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
python3 -I scripts/validate-template.py
```

CI targets Python 3.12, 3.13 and 3.14. See [testing procedures](docs/TESTING.md) for coverage and review checks.

## Roadmap

The nine-phase roadmap starts with the repository bootstrap and knowledge foundation, then adds retrieval, MCP, Agent Skills, heuristic generation, session and coverage management, benchmarks and public release preparation. Repository publication requires explicit approval from the project owner. [Roadmap](docs/ROADMAP.md)

## Contributing and license

Start with the contributor workflow and agent instructions. Use authorized testing environments and submit original or appropriately licensed knowledge with source attribution. [Contributing](CONTRIBUTING.md) · [Agent instructions](AGENTS.md) · [Security](SECURITY.md)

BugAtlas uses the MIT license. [License](LICENSE)
