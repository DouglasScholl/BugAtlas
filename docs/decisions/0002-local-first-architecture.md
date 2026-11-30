# ADR 0002 — Local-first architecture and integration boundaries

- Date — 2026-11-30
- Status — `ACCEPTED`

## Context

BugAtlas will provide structured exploratory testing knowledge to agents using an application under test. The core needs to remain portable across agent clients and usable without service credentials.

## Problem

Decide where to place reasoning, browser interaction and testing knowledge, and how to keep catalog contributions reviewable and results reproducible.

## Alternatives considered

- Combine reasoning, browser control and knowledge retrieval in one application that depends on an AI provider.
- Keep distinct interfaces for the agent, browser automation and locally operated knowledge services.

## Decision and rationale

Use the second design. The agent reasons, Playwright MCP handles browser interactions, and BugAtlas owns catalog data, retrieval, heuristics and testing context. Keep domain contracts independent of the protocol adapter. Start with versioned YAML and Pydantic when the catalog is built. YAML is suitable for Git review, and Pydantic can give contributors actionable schema errors. Plan SQLite with FTS5 for a local, rebuildable lexical index, structured filters and explicit ordering. Fit FastMCP at the transport boundary and publish portable instructions using the open Agent Skills specification.

## Consequences and impact

The core can remain free of LLM credentials. Stable IDs and ranking features support repeatable retrieval and evidence tracking. The planned lexical index depends on agreed vocabulary and ranking signals. Record catalog schema changes, probe FTS5 availability in supported SQLite builds before implementation and test retrieval on reproducible fixtures. Revisit dependency and protocol versions at adoption.

## References

[Architecture](../ARCHITECTURE.md) · [Roadmap](../ROADMAP.md) · [FTS5 documentation](https://www.sqlite.org/fts5.html) · [Agent Skills specification](https://agentskills.io/specification)
