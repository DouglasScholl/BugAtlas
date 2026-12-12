# Changelog

## Unreleased

- Add the `qa-exploration` methodology Skill and the `bugatlas-routine` adapter, and `bugatlas skills install --profile legacy|routine` with ownership-verified, backed-up migration. The default stays `legacy`.
- Stabilize the MCP contract: self-contained tool schemas, actionable diagnostics, observation enrichment without duplicates, derived discovery evidence and rejection of evidence attached only to another target.
- Package the full knowledge catalog and Agent Skills with the runtime wheel and source archive.
- Add platform-aware writable storage, zero-configuration MCP startup, `bugatlas doctor`, and
  explicit-destination skill installation and removal.
- Add private multi-platform distribution builds and isolated artifact smoke checks. No public
  packages or releases have been created.
- Document private installation, MCP setup, upgrades, storage and uninstall in English and
  Brazilian Portuguese.
- Established the BugAtlas Python source package and development environment.
- Added the Phase 01 smoke test, quality checks and Python GitHub Actions workflow.
- Documented the architecture, testing methodology, roadmap and agent handoff workflow.
