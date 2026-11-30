# BugAtlas

**Give AI agents the instincts of a QA engineer.**

BugAtlas is an open-source knowledge engine in development for AI-powered exploratory software testing. Agents with browser automation can exercise an application, but they often follow obvious paths and miss defects around boundary values, unusual state transitions and combinations of conditions. BugAtlas will help agents turn application context into exploratory hypotheses they can investigate and document.

## Planned architecture

BugAtlas provides a local knowledge catalog of defect patterns and exploratory heuristics. The roadmap adds contextual retrieval and session context. A compatible agent will use that information to reason about where to test. Playwright MCP will drive the browser and return observations from an authorized application. The agent can use those observations to record evidence and revise its hypotheses.

```mermaid
flowchart LR
    Skills["Agent Skills"] --> Agent["AI agent"]
    Agent <-->|"Context, knowledge and evidence"| MCP["BugAtlas MCP interface"]
    MCP <--> Engine["Retrieval, heuristics and session tools"]
    Catalog["Local knowledge catalog"] --> Engine
    Agent <-->|"Browser actions and observations"| Playwright["Playwright MCP"]
    Playwright --> Application["Authorized application under test"]
```

Planned capabilities include defect pattern retrieval, heuristic combinations, session tracking, coverage analysis, reproducible evidence reports and a benchmark for comparing agent testing effectiveness. BugAtlas is designed to run locally, with core capabilities independent of model providers and AI service API keys. See the [module boundaries](docs/ARCHITECTURE.md) and [testing methodologies](docs/EXPLORATORY_TESTING.md).

## Current status

Phase 02 provides 100 original defect patterns across 12 categories and 25 reusable testing heuristics. The catalog records applicability, expected behavior, observations, test oracles, uncertainty, evidence and false positives. Its versioned YAML is validated with Pydantic and checked for taxonomy and cross-reference consistency. All initial entries are marked for independent human QA review. [Catalog guide](knowledge/README.md) · [Project state](docs/PROJECT_STATE.md)

The development environment uses Python 3.12+, uv, Pytest with coverage, Ruff, Mypy and GitHub Actions. The roadmap covers contextual retrieval, MCP and browser-driven workflows. [Architecture decisions](docs/decisions/README.md)

## Development

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the repository root.

```sh
uv sync --locked
uv run bugatlas knowledge validate
uv run bugatlas knowledge stats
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
