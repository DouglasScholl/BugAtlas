# Architecture

## Current implementation

The installable package includes a local YAML knowledge catalog loader and developer CLI. Contributors edit records in `knowledge/`. The Python loader separates discovery, bounded safe parsing, strict Pydantic contracts and catalog-wide validation. It exposes an ID-ordered snapshot and field-specific diagnostics. [Catalog guide](../knowledge/README.md) · [Schemas](../knowledge/schemas/README.md)

`bugatlas.knowledge.load_catalog(Path(...))` takes a knowledge directory and returns the taxonomy and tuples of typed patterns and heuristics. If validation fails it raises `CatalogValidationError` with sorted `CatalogIssue` records. The CLI and the retrieval service call this interface. The retrieval service indexes the validated snapshot by stable IDs and facets in a disposable SQLite FTS5 file. It computes ranking, exclusions, explanations and related knowledge through a typed API. [Retrieval guide](RETRIEVAL.md)

## Planned module boundaries

The catalog, caller-supplied context and retrieval boundaries are implemented. The roadmap determines when the remaining interfaces become part of the package.

| Module | Responsibility and planned contract |
| --- | --- |
| Knowledge Catalog | Load and validate versioned YAML taxonomy, patterns and heuristics. Expose typed records with stable IDs and structured diagnostics. |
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

1. Contributors author human-readable YAML. Catalog validation checks schemas, controlled vocabularies and referential integrity before returning the source snapshot. The retrieval phase can then build a local index.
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
