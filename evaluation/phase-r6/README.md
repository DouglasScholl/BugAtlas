# R6 — integrated validation (fictional data, local)

Code under test: `da4390433f2b248c3b04ff65d980b5b16c1ed5c0` (base `fe1e6b5`, R5 merged by #58). Later
commits on the R6 branch change only the validator script's result handling, documentation and
the evidence files here. Windows 11 / CPython 3.12.0 and WSL2 Ubuntu / CPython 3.14.4. No agent
turn ran; no account, credential, credit, global install or user configuration was used or changed.

## What was run

| Check | Windows | Linux (WSL) |
| --- | --- | --- |
| Full suite | 678 passed, 11 skipped, 0 failed (533 s) | 689 passed, 0 skipped (352 s) |
| Ruff check / format / mypy strict | pass / pass / pass | pass / pass / pass |
| Catalog, Skill (8), package-resource, case-collision, R5 budget validators | pass | suite covers them |
| `validate_r6.py` against the wheel built **by SHA** and installed in a clean venv | 56/56 | 56/56 |
| Real Codex host (`codex app-server` 0.177.3) | 4 profile/Skill combinations | not available |

The 11 Windows skips are environmental and unchanged: symlinks need a privilege (4), a POSIX fake
`gh` script (7). They run on Linux (689 total). Windows `validate-template.py` reports CRLF working
copy files (autocrlf), not repository content; it was not used as evidence.

## Windows defects fixed (all six baseline failures)

| Test | Root cause | Fix |
| --- | --- | --- |
| `browser_accounting` ×3 (cancellation, downstream exit, long response) | After both pipes closed the proxy called `terminate()` before the event loop observed the child exit; on Windows that replaces the real status with 1. | `proxy.py` waits up to 5 s for a finishing child, then terminates. Semantics of accounting unchanged. |
| installer rollback `'slots'` vs `'2.0-new'` | Test helper took `parts[-3]`, which is the slot only for `<slot>/bin/python3`; Windows is `<slot>/python.exe`. | Helper uses the component after `slots`. Same assertion. |
| `benchmark_analytics` `'File exists'` | Localized OS text (WinError 183 on Windows). | Asserts the refusal itself: the output is named and was not overwritten. |
| `benchmark_evaluator` mode `0o700` | POSIX mode bits do not exist on Windows. | POSIX keeps the exact check; Windows asserts a writable directory. Not skipped. |
| `mypy installation/system.py:71` | `type: ignore[attr-defined]` is unused on Windows. | `[attr-defined,unused-ignore]` valid on both. |

## Legacy checkpoint on exact-pair sessions (pre-existing)

Root cause: the legacy output schema is closed and rejected `allowed_pairs`, which exact-pair
scopes serialize (the `full` fix at R5 did not reach `legacy`). Fix: the same output-description
member is declared in the legacy schemas. Scope, authorization and tool set are unchanged;
regression test `test_legacy_checkpoint_reads_exact_pair_sessions_without_widening_scope` checks
the four granted pairs, no cross product, and that an unknown session is still rejected.

## Installed-package validation (`validate_r6.py`, real STDIO, one new server process per call)

Profiles (26/5/26 tools, exact routine five, `source_revision`, profile and contract); routine
lifecycle start → observe → detail → record → replay → follow-up → finish; excluded operation
rejected; suspected defect without evidence flagged `missing`; idempotent replay; legacy and `full`
checkpoints read the routine session with exact pairs; telemetry (accepted + rejected = observed,
observed ≥ client calls, the refused write counted); ranking (routine top = both checkpoints =
`suggest_next_investigation`; legacy `explore_next` keeps routine order and lists unanchored by design);
Skills (six → two → six migration, backup, repeat no-op, locally edited Skill kept, unrelated
directory untouched, package equals source Skills); previous release `fe1e6b5` writes a session,
this release reads, continues and records, and the previous release reads and finishes it (rollback).

## Host (Codex app-server, isolated `CODEX_HOME`, repo-scope Skills)

| Server profile | Skills installed | Skills seen (repo) | Tools | Catalog via host |
| --- | --- | --- | --- | --- |
| legacy | legacy | 6 | 26 | `legacy` / `legacy-1` |
| routine | routine | 2 | 5 | `routine` / `routine-2` |
| full | routine | 2 | 26 | `full` / `routine-2` |
| full | legacy | 6 | 26 | `full` / `routine-2` |

All report `source_revision = da43904…`. Limits: no model turn, so activation by an agent and
usability are unproven; the host also loads the real user-scope `~/.agents/skills`, which cannot
be redirected on Windows (listed as `user` scope and untouched); Claude Code and Codex Desktop GUI
were not exercised.

## Real installation observed (read only)

The user's Codex config runs a source checkout at `24df8dd` (83 commits behind `fe1e6b5`,
no `_build.json`, so `source_revision` is `unavailable`), profile `legacy`, with the six legacy
Skills at user scope. It is not an R5/R6 installation.

## Default profile: not changed

ADR 0042 gate: (1) coordinated installer writing server profile and Skills together with joint
rollback — not implemented; (2) host discovery — shown here for an isolated config only; (3)
migration with an edited Skill and failure — shown for the Skills CLI, not for the installer; (4)
real-agent acceptance — not available; (5) rollback documented/tested — Skills rollback tested,
installer rollback of the profile not. The default stays `legacy`; see ADR 0043.

## Reproduce

`python scripts/build-private-distribution.py --output <dir>`, install the wheel in a clean venv, then
`<venv>/python -I evaluation/phase-r6/validate_r6.py --expected-revision <sha> --skills-source skills
--previous-python <venv of fe1e6b5> --previous-revision fe1e6b5…` and
`python evaluation/phase-r6/host_probe_codex.py --venv <venv> --profile routine --skills routine`.
Results: `results/`.
