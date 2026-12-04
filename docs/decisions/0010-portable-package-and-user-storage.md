# ADR 0010: Portable package resources and user storage

- Status: ACCEPTED
- Date: 2026-12-04
- Deciders: BugAtlas project owner
- Scope: package resource discovery, local writable state and installation behavior

## Context

The initial wheel contained Python modules but not the knowledge catalog or skills. Default
CLI and MCP paths pointed into the current working directory. Session storage used
`LOCALAPPDATA` on every platform, which did not follow XDG or macOS conventions.

## Decision

Keep the `uv_build` backend and package the complete knowledge catalog and six Agent Skills
under `bugatlas.resources`. Use `importlib.resources` to locate bundled read-only assets.
Canonical repository directories remain contributor sources and CI checks their exact data
against package copies. Use standard-library platform path selection with BugAtlas-specific
environment overrides rather than adding an app-directory dependency.

Place disposable indexes in cache storage and persistent session databases in data storage.
Apply supported session migrations when opening the database and never delete or replace the
database during package installation, upgrade or uninstall. Install skills only into an
explicit destination, record owned file hashes, preserve unrelated or locally modified files,
and do not alter MCP client configuration automatically.

Build artifacts in private CI. Keep public publication disabled until an authorized release
uses protected environment approval and PyPI Trusted Publishing; do not keep upload tokens.

## Consequences

- Pure Python wheels include runtime resources without making the package directory writable.
- A catalog update requires synchronizing package resources; CI detects stale copies.
- Applications use OS-appropriate cache, data, config and log paths, with explicit overrides.
- Local indexes can be rebuilt. Session history remains durable and receives additive schema
  migrations.
- Client configuration remains user-controlled. Skills are file-managed and removable by
  BugAtlas ownership manifests.
- PyPI, MCP Registry, marketplaces and public GitHub releases remain separate future actions.

## References

[Installation](../INSTALLATION.md) · [Architecture](../ARCHITECTURE.md) ·
[Sessions](../SESSIONS.md) · [PyPI Trusted Publishing guide](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/)
