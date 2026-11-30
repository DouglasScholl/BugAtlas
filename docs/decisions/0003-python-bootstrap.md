# ADR 0003 — Python bootstrap and dependency adoption

- Date — 2026-11-30
- Status — `ACCEPTED`

## Context

Phase 01 must provide an installable, typed Python package and reproducible development checks. Knowledge definitions, retrieval, protocols and benchmarking belong to later phases.

## Problem

Select the packaging and quality toolchain while minimizing installation and maintenance cost.

## Alternatives considered

- Install all anticipated packages in the bootstrap.
- Introduce tools and libraries at the first phase that needs them.

## Decision and rationale

Use a Python 3.12+ `src` layout. It lets the smoke test exercise the installed package and distribution metadata. Use uv for lock resolution and environment setup and uv_build for packaging. Use Pytest and pytest-cov for tests and coverage reports, Ruff for formatting and linting, Mypy for type checks and GitHub Actions for the supported interpreter matrix. Adopt only the libraries consumed by this phase, with zero runtime dependencies. Commit `uv.lock` and use locked installation in CI.

## Consequences and impact

Future phases must check the compatibility of Pydantic, YAML tooling and FastMCP before adding them. This phase requires no vector database, embeddings, LangChain, paid AI service, container runtime or frontend. SQLite, Agent Skills and Playwright MCP remain future adoption items. The first release mechanism will be considered during release preparation.

## References

[Testing](../TESTING.md) · [Project standards](../STANDARDS.md) · [Project metadata](../../pyproject.toml)
