# ADR 0010: Private source checkout as the current distribution

- Status: ACCEPTED
- Date: 2026-12-04

## Context

BugAtlas's Python wheel provides its modules and CLI, while the source checkout contains the versioned knowledge catalog, combination rules, and Agent Skills. The MCP server and most catalog commands resolve companion YAML from a configured source directory, with `knowledge/` as the default. The project is private and has no public package-registry release.

## Decision

Document an authenticated source checkout installed with `uv sync --locked` as the supported user and developer installation. Configure MCP to start in that checkout. Keep skills as portable directories copied from the same revision. Do not recommend `uvx`, `pipx`, or PyPI installation until distribution includes or explicitly locates the companion catalog and rules. Keep publication separate from repository privacy and require explicit owner authorization before a public release.

## Consequences

- New users need access to the private GitHub repository and Git, Python, and uv.
- The project environment has a reproducible dependency lock and includes all companion data.
- The current standalone wheel is not a complete user installation for catalog-backed workflows.
- A future package distribution needs a design and verification for catalog/rule resources, version alignment, and skill delivery.
- No new runtime dependency or architectural change is introduced by this decision.
