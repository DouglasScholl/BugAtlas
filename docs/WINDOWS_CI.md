# Windows distribution smoke failure

## Verified cause

PR #13 and PR #14 failed in the `windows-latest package install` job at
**Install and smoke test outside the repository**. The wheel and source distribution
both built and passed archive validation before the smoke step. The first failing
operation was the wheel command `bugatlas index build`; the source-distribution
install and later smoke operations were not reached.

The Windows Server 2025 runner used CPython 3.12.10. The smoke script created a
temporary path containing spaces and `Ω`. The CLI's index status output included that
path. Python's stdout used the Windows `cp1252` codec, which cannot encode U+03A9, so
`print()` raised `UnicodeEncodeError` and exited with status 1. The path itself, SQLite,
resource discovery, executable lookup, and package installation had already worked.

Evidence:

- [PR #13 run 47531096325](https://github.com/DouglasScholl/BugAtlas/actions/runs/47531096325),
  Windows job 145708227126.
- [PR #14 run 47538117472](https://github.com/DouglasScholl/BugAtlas/actions/runs/47538117472),
  Windows job 145730032684.

Both logs identify `src/bugatlas/retrieval_cli.py` output, then show
`UnicodeEncodeError: 'charmap' codec can't encode character '\\u03a9'` and process
exit code 1. The failing command and captured stderr were present in the GitHub job log.

## Fix and validation status

The CLI now keeps the host-selected encoding but configures stdout and stderr to use
`backslashreplace` for characters unsupported by that encoding. This preserves readable
paths and prevents console encoding from aborting an otherwise successful operation.
A regression test runs the CLI with a simulated `cp1252` stream and a path containing
`Ω`. The distribution smoke script also reports the failed command, exit code, platform,
Python version, locale and stream encodings, plus sanitized, bounded output.

The fix passed Linux CPython 3.12.14 validation: 244 tests (91% package coverage), Ruff,
formatting, strict Mypy, package resources and template validation. Wheel and sdist builds
were 320,254 and 184,382 bytes. Outside-checkout smoke passed for both artifacts, including
pip installation, uv tool install/uvx, doctor, catalog, skills, index, sessions, and the MCP
SDK handshake. Resource validation and skill installation also passed with the installed
package directory made read-only on Linux. This is Linux-only local evidence.

## PR #15 follow-up

The first Windows run on PR #15 passed `bugatlas index build`, confirming the original CLI
failure is fixed. It then failed when the smoke harness ran a plain `python -c` command to
print the installed package directory. That diagnostic path also contained `Ω`; CPython's
`cp1252` stdout raised `UnicodeEncodeError` and the command exited with status 1. The smoke
harness now transfers that path as hexadecimal filesystem bytes, which is ASCII-safe and
decoded by the parent process.

- [PR #15 Windows package run 47543354284](https://github.com/DouglasScholl/BugAtlas/actions/runs/47543354284),
  job 145746373389. It recorded the index command succeeding, then failed at package path
  discovery with `UnicodeEncodeError` on U+03A9.
- [PR #15 passing package run 47543809142](https://github.com/DouglasScholl/BugAtlas/actions/runs/47543809142),
  Windows job 145747797236. The complete smoke passed on Windows Server 2025 / CPython
  3.12.10 after the ASCII-safe handoff fix. Linux and macOS package jobs also passed on this
  head. The Python 3.12/3.13/3.14 and both template checks passed as well. PR #15 was merged
  at `b8c47bc` on 2026-12-06; its review history contained only an automated Codex comment.
  The active follow-up branch addresses the unresolved null-manifest rollback finding and the
  case-insensitive installation-guide path collision. The merge did not include independent
  human review.
