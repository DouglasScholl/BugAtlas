# Phase 09.7.6 — Frictionless Installation and Updates

Base: `main` at `543ea7105dcb3edeae27570f1aa8a43e34c69fd1` (verified). Task:
[TASK-048](agents/TASKS.md#task-048--frictionless-installation-and-updates). Decision:
[ADR 0036](decisions/0036-frictionless-installation.md). User guide:
[INSTALLATION.md](INSTALLATION.md).

## What a user does now

| Step | Windows | Linux |
| --- | --- | --- |
| Install | Download and run `BugAtlas-Setup.exe`, confirm, restart Codex | Download `bugatlas-install.sh` (+ bundle, or use `gh`), `sh bugatlas-install.sh`, confirm, restart Codex |
| Update | `bugatlas update` (with `gh`) or run the new Setup.exe | `bugatlas update` (with `gh`) or rerun the new script |
| Offline update | `bugatlas update --from <bundle>` (manifest next to it) | same |
| Undo update | `bugatlas update --rollback` | same |
| Check / fix | `bugatlas doctor`, `bugatlas repair` | same |
| Remove | Installed apps → BugAtlas, or `bugatlas uninstall` | `bugatlas uninstall` |

## User effort, before and after

The "before" counts come from the Phase 09.7 documentation for the normal Windows path. The
"after" counts are what the installers require, observed on Linux.

| Measure | Phase 09.7 (manual uv / guided script) | Phase 09.7.6 |
| --- | --- | --- |
| Prerequisites | Python 3.12+, uv (manual route), Git (checkout route), GitHub web access, separately supplied SHA-256 | Windows: none. Linux: `tar`, `gzip`, `sha256sum` (present on mainstream distros); `gh` only for online download/update |
| Manual commands to install | Manual: 7 (`uv` install, `uv python install`, `uv tool install`, `doctor`, Skills dry run + install, Git); guided: 1 command with a wheel path and a 64-character hash typed in | Windows: 0. Linux: 1 |
| Manual configuration edits | 1 TOML edit in `~/.codex/config.toml` (manual); manual migration of an existing entry (guided) | 0 (migration is automatic after confirmation) |
| Confirmations | Skills dry run, then repeat; guided `y` | 1 (`y` to the shown plan); Windows adds the SmartScreen prompt for an unsigned exe |
| Update | Checkout: 7 commands plus finding and stopping a locked process; wheel: download, obtain the hash, 3 commands | 1 command (`bugatlas update`) + 1 confirmation + restart |
| Checksums handled by the user | Yes | No (pinned in the script, or verified from `bugatlas-release.json`) |
| AI agent needed | In practice, yes | No |

Measured on Linux (CPython 3.12.13 bundle, local container): install **9.2–11.6 s**,
offline update **10.9–13.4 s**, and a repeated install (health check) **4.4–5.7 s**. The bundle download is
47.5 MB (`.tar.gz`), and each installed version takes about 155 MB. Windows durations are
recorded in the `Installers` workflow report (`lifecycle-windows.json`), when available.

## Validation

`scripts/validate-installer-lifecycle.py` runs each scenario against a real bundle, with
an isolated home directory. It checks files, the parsed Codex configuration, Skills,
session rows and exit codes. Synthetic "next release" bundles differ only in their recorded
revision (one of them has a deliberately corrupted catalog); they are not real releases.

| Scenario | Linux, local container |
| --- | --- |
| Fresh install preserves unrelated config and Skills | passed (11.0 s install) |
| Repeated installation (health check, no changes) | passed |
| Offline update keeps sessions, config, previous version | passed (10.9–13.4 s) |
| Invalid artifact integrity (engine and shell script) | passed |
| Failed activation (corrupt catalog in candidate) | passed |
| Update while an MCP server runs from a replaced version (kept until closed, then pruned) | passed |
| Rollback keeps sessions | passed |
| Rollback refused for a newer session schema | passed |
| Interrupted update (process killed while staging) | passed |
| Unavailable release channel (no `gh`, failing `gh`) | passed |
| Conflicting, malformed and inline Codex entries; `--codex no` | passed |
| Missing prerequisite (`tar`) | passed |
| Insufficient permissions (read-only install parent) | passed (non-root only) |
| Migration: uv tool + `env` override + custom session store | passed |
| Migration: source checkout + legacy unmanaged Skills | passed |
| Migration: Phase 09.7 guided installation (real script from `543ea71`) | passed |
| Uninstall, then repeated uninstall | passed |
| Setup.exe silent install, repeat, Windows uninstaller | not run (Windows) |

Linux runs: commit `128ebc9`, which carries the review fixes, passed all 17 applicable
scenarios as a non-root user, and so did the earlier commit `04923c5`. An earlier run as root passed 16; the permissions scenario cannot apply to root.
The full pytest suite passed at `04923c5` (494 tests in 440 s). At `128ebc9` the
installation unit and integration tests passed (41 tests).

**Not executed:** the `Installers` workflow (Linux and Windows) did not start on the
PR. No GitHub Actions run has been recorded in this repository since 2026-12-08, and the
earlier Phase 09.7 PR also had no hosted checks. The settings could not be inspected from
this environment. As a result, **the Windows bundle, `BugAtlas-Setup.exe` and every
Windows scenario are unvalidated**, and so is the release-preparation `assemble`/`publish`
path. Do not treat them as passed.

Unit and integration tests cover Codex ownership and preservation rules (29) and the
engine's failure paths (9). These include undo of a failed activation, the lock, and
offline integrity. A real Codex Desktop session was **not** exercised.

## Operator checks (cannot be automated here)

0. **Windows build and automated test:** enable GitHub Actions for the repository (or check
   its minutes), then rerun the `Installers` workflow on this PR. Alternatively, on a
   Windows machine with uv and Inno Setup 6, run the commands in
   [building the installers](ADVANCED_INSTALLATION.md#building-the-installers) and
   `validate-installer-lifecycle.py --bundle out\bugatlas-<version>-windows-x86_64.zip
   --setup-exe out\BugAtlas-Setup.exe`.
1. **Windows desktop:** on a Windows 10/11 account with Codex Desktop, run
   `BugAtlas-Setup.exe` interactively. Confirm the console plan, quit and reopen Codex,
   check that the BugAtlas tools are listed, and start a fictional session. Then run
   `bugatlas doctor` in a new terminal.
2. **Update with Codex open:** with Codex running, run the next Setup.exe (or
   `bugatlas update`) and restart Codex. Confirm the new version
   (`bugatlas version`) and that earlier sessions are still listed.
3. **Release:** run **Private release preparation** with `publish=false`, inspect the
   artifact, then rerun with `publish=true`. Approve the run in the `private-release`
   environment (create it with required reviewers first). Test `bugatlas update` from a
   managed install against that release.

## Limitations

- Supported platforms are Windows x64 and Linux x86_64 with glibc. macOS and arm64 use the
  [advanced installation](ADVANCED_INSTALLATION.md).
- `BugAtlas-Setup.exe` is not code-signed; SmartScreen and corporate policies may block
  it.
- Online updates and the Linux download need the GitHub CLI with a login; otherwise, use
  the offline path. No credentials are stored or requested by BugAtlas.
- Codex is the only client configured automatically. Claude Code and Cursor entries are
  detected and reported only.
- If a client keeps running across two updates, the oldest version is pruned only after the
  client closes. On Linux, a running server is detected through `/proc`.
- On Windows, the uninstaller keeps `logs` and `backups` in the program folder.
- The private release itself has not been created; that requires maintainer approval.
