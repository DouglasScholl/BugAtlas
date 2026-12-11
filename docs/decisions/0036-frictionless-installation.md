# ADR 0036 — Self-contained installers and versioned activation

Accepted for Phase 09.7.6, pending PR integration.

## Context

The Phase 09.7 guided installer required Python, a wheel, a separately supplied
SHA-256 and command-line flags. Manual installs required Git, uv and TOML edits.
Users could not install or update BugAtlas without help.

## Decision

- **Runtime bundle.** Each platform bundle contains a relocatable CPython 3.12
  (python-build-standalone, fetched and checksum-verified by the pinned uv) with
  BugAtlas and its hash-locked dependencies preinstalled. Installation copies a
  verified tree, so the user's computer needs neither pip nor network access.
  Every launch uses `python -I -m bugatlas`, which avoids console-script shims
  that embed build paths.
- **Windows.** `BugAtlas-Setup.exe` is a per-user Inno Setup 6 installer (free,
  conventional and available on GitHub Windows runners). It copies the bundle and
  runs the engine in a console. The console shows the plan and asks for
  confirmation. The Windows uninstaller calls the same engine.
- **Linux.** Each release renders `bugatlas-install.sh` and pins the bundle name
  and SHA-256 in it. The script verifies that SHA-256 before it executes anything
  from the bundle. It uses a bundle next to it (offline) or downloads one with
  the user's existing `gh` login.
- **Engine.** `bugatlas install|update|repair|uninstall` (stdlib-only
  `bugatlas.installation`). A version is staged in `slots/<version>-<rev>`. It is
  verified with temporary storage (identity, package doctor, MCP STDIO tool
  listing), then activated: Skills, state/`active` pointer, Codex entry and
  launcher. Every activated step has an undo, and the previous slot is kept for
  `update --rollback`. The Codex entry points at the slot's Python, so a running
  client keeps its old process and Windows file locks never block an update.
  Locked old slots are pruned later.
- **Codex configuration.** Ownership comes from recognized BugAtlas launch
  commands. An edit is accepted only if re-parsing proves that the only change is
  the `mcp_servers.bugatlas` table. Explicit `env`, extra server flags and other
  keys of that entry are kept. Foreign, inline or ambiguous definitions stop the
  operation unchanged.
- **Release channel.** A manually triggered workflow prepares the artifacts,
  `bugatlas-release.json` and `SHA256SUMS`. It creates a private GitHub release
  only when `publish` is selected and the `private-release` environment is
  approved. Updates check that the tag commit, the manifest, the bundle metadata
  and the installed runtime report the same revision. No tokens are stored; `gh`
  owns authentication.
- **Data.** Sessions are never copied, restored or migrated by the installer. A
  rollback is refused when the session database schema is newer than the
  previous version supports.

## Consequences

Each retained version uses about 155 MB on Linux (measured). Windows keeps the bundle
payload for uninstall. Codex is the only client configured automatically; Claude
Code and Cursor entries are detected and reported. The executable is not
code-signed, so Windows SmartScreen asks for confirmation. Linux supports glibc
x86_64 only. The Phase 09.7 `scripts/install-bugatlas.py` is replaced, and its
installations are migrated.
