# Technical standards

| Topic | Convention |
| --- | --- |
| Naming | Use descriptive English names, `snake_case` for Python modules and functions and `PascalCase` for classes. |
| Organization | Keep the `src` layout. Group code by the module boundaries and introduce explicit contracts when a use case needs them. |
| Types and errors | Type public interfaces and keep Mypy strict for `src`. When services are introduced, give callers actionable error context and keep sensitive data out of errors. |
| Logging | When needed, use standard-library logging and safe identifiers. Minimize data and secrets in logs, evidence and handoffs. |
| Documentation | Write in English. Update contracts, instructions and task records with behavioral changes. Keep durable decisions in ADRs. |
| Dependencies | Resolve through uv and commit `uv.lock` with dependency changes. Review compatibility, license and maintenance before adding dependencies. |
| Tests | Use Pytest with deterministic fixtures, isolated state and authorized environments. See [testing procedures](TESTING.md). |
| Quality | Use Ruff for linting and formatting and Mypy for type checks. Record observed outcomes and follow the review workflow. |

Justify exceptions in the task record. Record architectural exceptions in an [ADR](decisions/README.md).

## Commits

Use `<type>(<scope>): <description>` in concise, imperative English for commits and PR titles. The allowed types are `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `style`, `ci`, `build` and `revert`. Link the task in the body or use `Refs: TASK-001`.

Make atomic commits using the authorized Git identity. See the [commit, PR, review and merge procedure](../CONTRIBUTING.md#commits-and-pull-requests).
