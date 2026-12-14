# R6 — integrated validation (fictional data, local)

Code under test: `ada905405426bef241df7ccf9440fe5ffbaed5e5` (base `fe1e6b5`, R5 merged by #58). Later
commits change only documentation and evidence files. The full suites ran on `cc342f8` (identical code; `ada9054`
renames an unused test variable and its test, Ruff, format and mypy were re-run). The Linux installer end to end was not run (no
Linux bundle: building one needs uv inside WSL). Windows 11 / CPython 3.12.0 and WSL2 Ubuntu / CPython 3.14.4. No agent
turn ran; no account, credential, credit, global install or user configuration was used or changed.

## What was run

| Check | Windows | Linux (WSL) |
| --- | --- | --- |
| Full suite | 687 passed, 11 skipped, 0 failed (643 s) | 698 passed, 0 skipped (418 s) |
| Ruff check / format / mypy strict | pass / pass / pass | pass / pass / pass |
| Catalog, Skill (8), package-resource, case-collision, R5 budget validators | pass | suite covers them |
| `validate_r6.py` against the wheel built **by SHA** and installed in a clean venv | 56/56 | 56/56 |
| Real Codex host (`codex app-server` 0.177.3) | 4 profile/Skill combinations | not available |

The 11 Windows skips are environmental and unchanged: symlinks need a privilege (4), a POSIX fake
`gh` script (7). They run on Linux (698 total). Windows `validate-template.py` reports CRLF working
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

All report `source_revision = ada9054…`. Limits: no model turn, so activation by an agent and
usability are unproven; the host also loads the real user-scope `~/.agents/skills`, which cannot
be redirected on Windows (listed as `user` scope and untouched); Claude Code and Codex Desktop GUI
were not exercised.

## Real installation observed (read only)

The user's Codex config runs a source checkout at `24df8dd` (83 commits behind `fe1e6b5`,
no `_build.json`, so `source_revision` is `unavailable`), profile `legacy`, with the six legacy
Skills at user scope. It is not an R5/R6 installation.

## Coordinated installer gate (added after the first review)

`bugatlas install --tool-profile routine` and `bugatlas profile set routine|legacy|show` change the
Codex server arguments, the Skills and the installation record together (`installation/lifecycle.py`),
verify the pair (`verify_profile_pair`: server tools, Skills dry-run, Codex entry) and restore all three on
any failure. The Codex configuration is now read and restored byte for byte (a CRLF file used to come
back as LF). Tests: `tests/integration/test_installation_profile.py` (switch and back, injected failure at
verification and after the Skills changed, edited Skill kept, routine without a managed entry refused,
rollback to a runtime without profiles, CLI dispatch).

Real installer end to end (`installer_profile_e2e.py`, Windows, real bundle built from the SHA, isolated
home, real Codex app-server, 19/19): fresh `--tool-profile routine` install, host sees the two Skills,
five tools and `routine-2` with the bundle revision; `profile set legacy` leaves six Skills, no profile
argument and the host sees `legacy-1`/26 tools; switching again keeps a locally edited Skill; unrelated Codex
settings and Skills are intact at every step. The Windows user PATH (global registry) was not written: the
install step replaces only the two PATH functions.

## Permission assertions on Windows

Replacing `0o700` by "is writable" would have removed a guarantee, so it was not kept. The collection
store now gets a protected owner-only ACL on Windows (`restrict_to_owner`, fail-closed), inherited by
everything created inside it, and the test reads the DACL (`icacls /save`): protected, owner present, no
principal beyond the owner, SYSTEM, Administrators and Owner Rights. A negative control (restriction
disabled) fails the test in this environment, where the temp directory grants Everyone full control.
Not covered: the runtime session, telemetry and offer stores also pass POSIX modes that Windows ignores;
under `%LOCALAPPDATA%` they inherit the per-user ACL, but a store placed under a permissive directory is
not restricted. That is recorded as a known limitation, not fixed here.

## Context-budget limitations that remain (not waived)

- Stress case, seven optional `scope_offset` pages plus one executed investigation: 9 calls and 19,287 B
  (request plus delivered text; 21,533 B by content array) exceed the average limits of 1.5 calls and 3,500 B. The
  optional flow and its telemetry are kept, not excluded.
- Static and per-response ceilings pass on the tested cases and the ordinary-flow averages pass; the
  `full` checkpoint is bounded at 8,000 B (7,664 B on the large session) with explicit omission, and if the
  scope alone exceeds it fewer complete targets show with `scope_projection`.
- Tokens were not observed; usability and savings from the Skills are unproven (no agent turn).
- R5 budget script re-run in R6: all 155 measured rows ok on the tested cases.

## Default profile: not changed

ADR 0042 gate: (1) coordinated installer — done, tested and run end to end; (2) host discovery — shown for
the installer-written config with the real host; (3) migration with an edited Skill and a failed install —
done; (5) documented and tested rollback — done. (4) Real-agent acceptance — NOT met: no agent turn ran
(no credits or account use were authorized), and the user's actual agent-facing installation is a stale
checkout, so it was neither upgraded nor switched. The default stays `legacy`; see ADR 0043.

## Reproduce

`python scripts/build-private-distribution.py --output <dir>`, install the wheel in a clean venv, then
`<venv>/python -I evaluation/phase-r6/validate_r6.py --expected-revision <sha> --skills-source skills
--previous-python <venv of fe1e6b5> --previous-revision fe1e6b5…` and
`python evaluation/phase-r6/host_probe_codex.py --venv <venv> --profile routine --skills routine`.
Results: `results/`.

## Review follow-up

The review of `ada9054` found that `profile set` planned on installation state read before waiting for the
lock. It now re-reads the record under the lock and stops if the slot, revision or profile changed
(regression test with an injected race). After that change only the installation tests (25 passed), Ruff,
format, mypy and the installer end to end (19/19, rebuilt bundle from the new SHA) were re-run; the full
suites were not repeated because no other code changed.

## Real-agent gate (ADR 0042 item 4): BLOCKED, not passed

R6 is technically integrated (PR #59). Item 4 requires a real agent session on the installed `routine` build with a real operation, an executed outcome with evidence and a persisted finish. Four sessions were attempted on the exact wheel `eabf976` (Codex `gpt-6-luna`, medium effort, existing subscription, routine-2, the two R5 Skills, fictional fixtures, sandbox never loosened). None reached an executed investigation:

1. Shell route, approval policy unset: host `approval request failed` for every command.
2. Shell route, `approval_policy=never`: host `blocked by policy` for every command.
3. Browser route (loopback Playwright, no shell): `start_exploration` rejected (`prohibited_url`, then `restriction_conflict`) because of the scenario wording; the Skills were active.
4. Browser route, corrected declaration (verified before the turn through the installed SDK): `start_exploration` accepted; `browser_navigate` refused by the host (`MCP tool call requires approval, but approval policy is never`); the agent then sent an out-of-scope operation (`authorization_operation`, correctly refused). 4 BugAtlas calls and 1 Playwright call, 5,278 result bytes, 126,067 input tokens (114,944 cached), 1,261 output tokens, zero investigations.

Granting the host approval for the local browser tool is a maintainer decision and was not taken. Evidence: `results/real_agent_gate_summary.json` and the per-attempt logs; scripts `real_agent_gate.py` (shell route), `real_agent_gate_web.py` (browser route), `playwright_preflight.py` (model-free) and `gate_acceptance.py` (deterministic verifier, tested by `tests/unit/test_r6_gate_acceptance.py`). Passing requires a real browser or program operation, an executed (not `blocked`) outcome with evidence recorded after it, and a finished investigation with observation and evidence in the persisted report. Text written by the agent is never proof.


### Recovery on 2026-12-14

The four original attempts above are unchanged. Later evidence has different sources.

- On 13 December the isolated catalog pilot recorded one successful catalog call, four refused starts and no session. TASK-056 documents the telemetry and the reconstructed false conflict. PR #63 (`05e36b0`) fixed the catalog matcher. Individual historical bodies were unavailable.
- The operator reported three more starts from qa-lab-2 before Playwright. First, a misplaced statement, a 105-character environment with a URL, a URL in excluded targets and an oversized excluded operation. Second, a 508-character multiline statement and a URL in restrictions. Third, a 135-character method statement omitted all six restrictions. The third refusal must remain non-retryable and require the operator. PR #64 uses reconstructions. The original transcript was unavailable here.
- [Recovery extract](results/recovery_2026-12-14.json) records the wheel built from PR #64 at `a8ac01a4438f97b25369917a81cf876a8092f030` (SHA-256 `0a736f19e8e18f5d3d263da8644be36e3ceaa064856b79e3cb644344b34dd538`). This revision is separate from the draft branch. A separate installed STDIO check confirmed the revision, `routine`, `routine-2` and the five tools. The model-free STDIO reference accepted the scope, refused the URL and accepted the next observation. The initial npx handshake timed out and Chromium failed inside the terminal sandbox. With the local Playwright MCP 0.0.87 executable, an isolated temporary home and sandboxed Chromium on the Cloud host, the preflight found both Skills and five routine tools, filtered the fictional invoices, paged and blocked a second loopback origin.
- Pilot A on that wheel stopped at the model endpoint with HTTP 403 (domain forbidden). The agent made zero MCP calls, zero Playwright calls, zero corrections and recorded no session. Pilot B was not dispatched because it depends on the same unavailable endpoint. The preflight does not count as an investigation.

Keep this PR in draft. After #64 integrates, synchronize with main and build the integrated SHA. Use an authorized host that permits model access and isolated local browser calls. Repeat A with the prepared declaration and B with natural paragraphs, without a prepared tool payload. Limit each run to 15 Playwright calls or 10 minutes, whichever comes first. Verify an observed relation or transition, evidence, recorded outcome and persisted finish in the same session. Record calls, rejections and corrections. Review the exact updated draft before integration. Keep legacy as default and R7 suspended.
