# ADR 0013: Safe skill migration and destination defaults

- Status: ACCEPTED
- Date: 2026-12-05
- Deciders: BugAtlas project owner
- Scope: Agent Skills installation and migration

## Context

Phase 09.3 introduced per-file ownership manifests and correctly refused to replace
unknown skill directories. Existing BugAtlas installations created before those manifests
were therefore blocked along with unrelated skills. Codex documents `~/.agents/skills` as
its user-level skill directory, while other supported clients use different conventions.
Windows also exposed a need for precise, recoverable installer failures.

## Decision

- Use `~/.agents/skills` as the Codex default on Windows, Linux and macOS. Preserve an
  explicit `--destination` override. Require an explicit path for clients without a safe,
  shared default.
- Recognize legacy BugAtlas folders only when the skill's frontmatter name agrees and the
  files match known BugAtlas paths and content. Directory names alone do not establish
  ownership.
- Require `--migrate-legacy` for replacement. Show the proposed migration under `--dry-run`.
  Back up recognized folders before replacement and restore them automatically if install
  fails. Leave unrelated, ambiguous, symlinked and user-extended directories unchanged.
- Keep dry runs read-only. Report the resolved path, failed operation, and whether changes
  were applied or restored. Give Windows lock guidance without stopping processes.
- Preserve the package's host-neutral storage and client-configuration boundaries. BugAtlas
  does not edit client configuration or terminate processes.

## Consequences

- Codex onboarding needs one less path argument and still previews exact operations.
- A legacy directory with unknown files requires manual review and remains intact until the
  user resolves ownership.
- The migration backup sits beside the skills directory in a
  `<skills-directory>.bugatlas-backups` folder and may contain local edits. The user can
  recover files from it after a successful migration.
- Host-specific skill discovery remains outside package-level validation.

## References

[Installation](../INSTALLATION.md) · [Windows CI findings](../WINDOWS_CI.md) ·
[IMP-001–005](../IMPROVEMENTS.md) ·
[Codex skill directories](https://developers.openai.com/api/reference/cli) ·
[ADR 0011](0011-portable-package-and-user-storage.md)
