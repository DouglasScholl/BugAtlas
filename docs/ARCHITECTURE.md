# Architecture

## Current implementation

The installable `src/bugatlas` package exposes `bugatlas.__version__` from its distribution metadata. `pyproject.toml` defines packaging and tooling, and `uv.lock` resolves the development environment. The unit test imports the installed package. The retained Git and Markdown template supplies agent instructions, decisions, checkpoints and handoffs.

## Planned module boundaries

These are conceptual boundaries for future interfaces. The roadmap determines when each becomes part of the package.

| Module | Responsibility and planned contract |
| --- | --- |
| Knowledge Catalog | Load and validate versioned YAML definitions of defect patterns, heuristics, applicability, exploration, expected behavior and sources. Expose validated records with stable IDs and validation diagnostics. |
| Context Analysis | Represent agent-supplied features, roles, states and constraints as typed application context. Preserve unknowns explicitly. |
| Retrieval Engine | Accept validated context and filters. Index catalog records locally and return ranked matches with reasons, source IDs and stable tie-breaking. |
| Heuristic Engine | Combine compatible testing dimensions using catalog rules and context. Return traceable hypotheses with their inputs and constraints. |
| Session Management | Persist session charters, hypotheses, observations, findings and unresolved scenarios through explicit local operations. Retain stable identifiers for repeatable recording. |
| Coverage Analysis | Compare session observations against scoped features, risks, states and test dimensions. Report investigated and unexplored areas with their evidence. |
| Reporting | Convert session observations and findings into structured reports with prerequisites, steps, expected and observed behavior and references to sanitized evidence. |
| MCP Interface | Validate protocol inputs and delegate to application services. Return structured results and actionable errors. Domain modules remain usable through local Python interfaces. |
| Agent Skills | Provide short portable instructions with references loaded as needed, following the open Agent Skills specification. |
| Benchmark Framework | Run controlled comparisons on authorized, intentionally defective fixtures. Record versions, budgets, scenarios, matching rules and observed outcomes. The benchmark consumes the supported interfaces. |

## Planned data flow

1. Contributors author human-readable YAML. Catalog validation checks schema and referential integrity before a record enters the local index.
2. An agent supplies application characteristics. Context Analysis validates the input and preserves unknowns for filtering and ranking.
3. Retrieval returns explainable matches. The Heuristic Engine can combine compatible dimensions into hypotheses with source IDs.
4. The agent chooses hypotheses and uses Playwright MCP for browser interactions. Session Management records scoped, sanitized observations supplied by the agent.
5. Coverage Analysis and Reporting consume session records. The benchmark measures outcomes using pinned fixtures, agent configuration and documented budgets.

## Dependency rules

- Domain contracts stay independent of MCP, browser drivers and AI providers. Application services compose catalog, context, retrieval and session operations. The MCP interface is an adapter over those services.
- Keep interfaces explicit and data local by default. Favor stable identifiers, deterministic validation and reproducible ranking. Rebuild an index from the catalog when needed.
- Keep source knowledge, generated indexes and session evidence distinct. Validate across the boundary, include actionable diagnostics and avoid partially accepting invalid knowledge.
- Skills progressively disclose instructions. Reports distinguish observations from hypotheses and use evidence to support defect claims.
- Keep dependencies minimal and introduce each at the phase that uses it. See the [architecture decisions](decisions/README.md).
