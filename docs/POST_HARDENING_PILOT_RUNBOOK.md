# Post-hardening exploratory pilot runbook

This is a separate operator checklist for a future exploratory pilot after Phase
09.4.8.6 review and merge. It supplements, and does not replace or edit, the frozen
[third-pilot protocol](THIRD_PILOT.md). This runbook authorizes no browser session;
the operator must separately confirm approval and the target before execution.

## Revision and environment record

Before setup, record these exact values in the run record. A missing value is a
NO-GO.

| Item | Required value/check |
| --- | --- |
| BugAtlas | Full 40-character SHA of the approved `main` merge containing PR #35 at `fc4edae8c7ea04bd0f9208d4cd6ba23dad823b13`, telemetry fix `16da11de6818a511dca96cfbe29cfe0a9d7dccca`, and the reviewed Phase 09.4.8.6 validation. Verify with `git rev-parse HEAD` and `git merge-base --is-ancestor <required-sha> HEAD`. Do not substitute an unmerged task branch. |
| Validation reference | `fc4edae8c7ea04bd0f9208d4cd6ba23dad823b13` (PR #35 merge); validation PR merge SHA must be added to the run record once merged. |
| Python and BugAtlas SDK | CPython 3.12 or newer; record exact patch release. Validation used CPython 3.12.14 and Python MCP SDK `mcp==1.30.0`; record the installed SDK and package versions. |
| Host and MCP runtime | Record operating system/build, Codex Desktop/client version, BugAtlas launch command, transport and environment variables with secrets removed. Record Playwright MCP package/version and launch arguments separately. |
| Skills and knowledge | Install all six bundled BugAtlas Skills from the pinned BugAtlas package. Record the six installed Skill names and the exact package revision. Record catalog taxonomy/content version and targeted pattern/rule versions when cited. |
| Target | Operator-approved disposable application, revision/build, isolated test account and fresh data seed. Record authorization for ordinary synthetic create/edit/submit/simulated completion. Explicitly prohibit deletion, real external effects and unapproved operations. |
| Browser setup | Isolated browser profile, fresh disposable application state and the approved Playwright MCP instance. Record headless/headed mode, display arrangement, browser version and MCP launch flags. |

Do not inspect application source, databases, challenge definitions, solutions,
ground truth or prior pilot reports while acting as the tester. Do not replay captured
requests, probe hidden endpoints, bypass permissions, inject faults or manipulate
application internals. BugAtlas does not launch or control the browser.

## Preflight

1. Verify the exact merged BugAtlas SHA and required ancestors; confirm the repository
   remains private and the Skills-only/full MCP configuration intended for this
   exploratory run is recorded.
2. Install or upgrade BugAtlas from the pinned artifact. Run `bugatlas doctor
   --format json` and require `ok: true`. Run `bugatlas skills validate` and
   `bugatlas knowledge validate`. Record outputs and the package source.
3. Start the configured local MCP server and query its live `tools/list` schemas.
   Save a sanitized schema snapshot and confirm the four public high-level tools:
   `start_exploration`, `explore_next`, `record_outcomes`, and
   `finish_exploration`. Check request/response schemas and descriptions for the
   pinned contract. Confirm the official MCP client can initialize and make a
   harmless local catalog query before opening the target application.
4. Discover the live Playwright MCP tools and schemas. Record whether request
   summaries/details and console messages are available. Use equivalent browser
   capabilities for any later comparison arm. Confirm the host's headed/display
   configuration if visibility is required; `--isolated` alone does not make a
   browser visible.
5. Create a fresh BugAtlas session with the documented public start contract, a
   human-readable target label, explicit structured allow/deny scope and incomplete
   initial context. Use a new session database or isolated store for this pilot.
   Preserve the returned authorization digest and session ID in the run record.
6. Open a fresh browser profile on the disposable application and verify the seed
   state. Independently initialize a browser-call counter before any navigation or
   tool call.

Do not continue if a live schema differs from the recorded public contract, a Skill
is missing, authorization is ambiguous, the test data is not disposable, telemetry
storage is unavailable without an approved fallback, or the browser state is not
isolated.

## Authorized workflow

Use the four high-level BugAtlas tools for normal exploration. Follow the installed
Skills and the public schemas. Use `explore_next` to record observations, relationships,
and progressively discovered functionality. Keep newly observed components under the
already authorized target and operations. A new target or operation requires explicit
operator authorization and an updated scope before use. Register and investigate
eligible candidates, record outcomes in batches, and continue discovery after
registered investigations complete when authorized effort remains. Finish with a
specific termination reason and preserve all untested work and known gaps.

Evidence must be sanitized and linked to the observed functional behavior. Use
session-scoped evidence handles, not local artifact paths. Keep raw headers, cookies,
tokens, personal data and full response bodies out of BugAtlas observations. Runtime
and console messages are leads; a defect finding still needs a functional oracle and
visible or durable evidence.

## Independent call accounting and telemetry

- Enforce a hard maximum of **120 browser tool calls**. Count every browser tool
  invocation, including navigation, action, request/response inspection, console
  inspection, failed, rejected and timed-out calls. Stop at the limit and report
  remaining work.
- Maintain the browser count independently from BugAtlas MCP events. Save the
  host-side counter or invocation log; do not infer browser calls from session
  interactions or BugAtlas telemetry.
- Collect native BugAtlas telemetry from its local telemetry store after the run.
  Reconcile dispatch-level physical calls and rejections with the host record where
  available. Keep investigation `interactions`, browser calls, BugAtlas calls,
  retries/recovery attempts, elapsed time and any host-provided token usage separate.
- If an observation source is missing or unavailable, record it as unavailable,
  never as zero. BugAtlas telemetry cannot see host failures before dispatch or
  separate browser tools; report those from the host counter.
- Record MCP request/response sizes only as payload bytes, not wire bytes or tokens.
  Do not estimate token use from JSON size.

## Evidence and diagnostic record

Preserve the sanitized run charter and structured authorization, session/checkpoint
revision, final checkpoint/report, native telemetry database or safe export, host
browser-call accounting, schema snapshots, Skill/version record, environment versions,
evidence handles, and a short diagnostic timeline. Preserve each failed request's
safe error category and recovery attempt without copying secrets or raw application
content. Keep original pilot observations distinct from reconstructed or scripted
validation data. Record evidence storage location and access restrictions.

At completion, reconcile the browser counter independently, confirm telemetry status
and retention completeness, verify report/checkpoint revision consistency, list all
registered and unresolved investigations, record explicit termination reason, and
identify limitations and unavailable measurements.

## Early termination reasons

Stop immediately and report the exact reason if any of these occurs:

- authorization, target ownership, account role or disposable state is uncertain;
- browser scope would exceed approved actions or the 120-call maximum is reached;
- the live MCP contract or Skill set does not match preflight;
- session revision, authorization digest or checkpoint consistency cannot be
  recovered safely;
- telemetry is incomplete and there is no independent host-side accounting;
- required application/oracle evidence is unavailable;
- external effects, sensitive data, permission boundaries or unexpected production
  state appear;
- the operator requests stop, or another explicit safety or environment blocker
  prevents valid continuation.

An early stop is a valid explicit termination. Preserve the unfinished work and the
reason; do not label the product fully explored.

## GO / NO-GO

**GO only when every preflight item passes:** reviewed and merged exact revision is
pinned; live MCP and browser schemas are recorded; six Skills and catalog validate;
fresh session and isolated browser are verified; target and operations are explicitly
authorized and disposable; independent browser call accounting and local telemetry
are ready; evidence and diagnostic storage are available; operator confirms the
120-call limit and stop conditions.

**NO-GO** for any missing review/merge, revision pin, live schema verification,
independent call counter, authorization, isolation, telemetry path, or evidence
preservation requirement. No equivalent Playwright-only control or official
benchmark is included in this pilot runbook. Keep both pending and follow their own
approved protocols.
