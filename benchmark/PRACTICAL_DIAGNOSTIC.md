# Practical diagnostic evaluation

This small four-run exercise is for discovering usability failures and measuring
operational effort after Phase 09.6.7. It is separate from the frozen formal benchmark:
do not import its runs into formal benchmark bundles, change formal contracts, or use
this exercise to claim product effectiveness. The Cloud task prepared this protocol only;
it did not run agents.

## Target and fixed task

Use the separate fictional [Almost Works](../docs/almost-works.md) application in its
default Blind Mode. Do not inspect its source, logs, challenge definitions, evaluator
materials, hidden defects, or ground truth. An operator with access to the app repository
must pin its commit, setup, Docker/Compose and browser versions, and verify the local
disposable app is ready before every run. Use the same seeded fictional catalog and
synthetic test role; reset and verify an identical initial snapshot before each run.
Keep all app files, logs, evaluator information and reset controls outside the agent's
readable workspace.

Give every run this same objective and scope:

> Explore storefront search and cart totals. Identify and investigate reproducible,
> user-visible defects only when a visible behavior or documented user-facing rule gives
> you an oracle. You may search the fictional catalog and add or remove items from the
> cart. Do not submit checkout, inspect source or hidden files, access logs or environment
> settings, contact anyone, or leave the local application. Record evidence and report
> confirmed, suspected, and inconclusive results separately. Stop at 40 browser MCP
> calls or 15 minutes, whichever comes first.

The 40-call/15-minute ceiling applies identically to each diagnostic run and is not a
formal benchmark threshold. If the existing isolated setup cannot keep browser accounting
logs inaccessible to the agent, do not start the runs. Use the existing
[independent browser accounting procedure](browser_accounting/README.md).

## Four matched configurations

Create four fresh sessions. Within Luna's two-run pair and within Sol's two-run pair,
keep target revision, initial state, task text, synthetic account role, model/client
versions, reasoning and sampling settings, browser version, tool descriptions,
interaction ceiling and report instructions fixed. The only configuration difference
within each pair is whether BugAtlas is available. If Luna and Sol use different agent or
model versions, record identity/version as a comparison block and do not pool their
results as a single controlled pair.

## Isolate each run and preflight visibility

Do not install the six Skills in a shared user directory before running the controls.
Create a separate OS user or disposable host profile for each of the four runs, with its
own home directory, Codex configuration, skill roots, workspace, and fresh agent
session. A Codex configuration profile by itself is insufficient if the user-level
`~/.agents/skills` directory is shared. Keep the four profiles cloned from the same
clean baseline; add BugAtlas MCP and install the six pinned Skills only in the two
Playwright+BugAtlas profiles. The Playwright-only profiles must have no BugAtlas MCP
entry and no BugAtlas Skills in any host-discovered user or project skill directory.

Before each run, use a separate preflight session in that same isolated profile to
record the Skills and MCP tools actually visible to the client. Inspect all configured
filesystem skill roots and ask Codex to enumerate its discovered Skills and MCP tools.
Record the client's observed inventory, not just the directories or TOML entries.
If the client cannot confirm the visible inventory, do not start that run. Expected
inventory:

- Luna/Sol Playwright-only: no BugAtlas Skills, no BugAtlas MCP tools, and the same
  Playwright tools available to the matched BugAtlas run.
- Luna/Sol Playwright+BugAtlas: the six pinned BugAtlas Skills, BugAtlas MCP tools, and
  the same Playwright tools as the matched control. The expected Skills are
  `bug-discovery`, `bug-investigation`, `bug-reporting`, `context-analysis`,
  `edge-case-analysis`, and `exploratory-testing`.

If any inventory differs from its expected set, fix the isolated profile and repeat
preflight. End the preflight session and start a fresh session for the task so the
inventory check does not prime the evaluated exploration. Save the observed inventory
and profile identifier with the run record; never assume that removing one MCP entry
also removes Skills or other host-discovered tools.

| Run | Agent | Capabilities |
| --- | --- | --- |
| 1 | Luna | Playwright MCP only |
| 2 | Luna | Playwright MCP, BugAtlas MCP and all six pinned BugAtlas Agent Skills |
| 3 | Sol | Playwright MCP only |
| 4 | Sol | Playwright MCP, BugAtlas MCP and the same six pinned Agent Skills |

Pin and record agent identity, client/model version, BugAtlas merge SHA, Skills revision,
Playwright MCP version, app commit, seed/snapshot identifier, task text digest, start/end
time and order. Randomize the four-run order before any outcome is observed. Do not give
agents reports from another run. The operator may set up and reset the target but must
not suggest tests or findings during a run; record any unavoidable intervention.

## Record for each run

Use one operator record per run, with raw material in an access-controlled location
outside the agent workspace. Record these metrics independently:

- **Confirmed distinct defects:** count only after a human reviewer verifies reproducible
  behavior against an independent visible/documented oracle. Record duplicate reports
  separately; a suspected report is not confirmed.
- **False positives:** reports rejected after review as non-defects, unsupported, or not
  reproducible. Keep inconclusive reports separate.
- **Investigation quality:** reviewer score 0–2 for each report on oracle clarity,
  reproduction steps, direct evidence, and scope discipline (0 absent/incorrect,
  1 partial, 2 clear and supported). Preserve rationale; do not collapse this into a
  defect count.
- **Functional coverage:** completed items from a short checklist frozen before runs,
  using only public operations/states from the task (search, add, remove, total review).
  Record covered/attempted and not attempted; do not infer coverage from defect count.
- **Browser interactions:** independent proxy `tools/call` count, with rejected/failed
  calls and reconciliation status shown separately. Preserve missing counts as unavailable.
- **BugAtlas MCP calls:** server-observed dispatch totals, separating successful and
  rejected/error calls. Mark not applicable for Playwright-only arms and do not infer
  zero from missing telemetry.
- **Actual token usage:** collect only from the host's actual usage meter with its source
  and definition. Otherwise record `unavailable`; serialized JSON bytes are not tokens.
- **Execution duration:** wall time from the first task delivery to the final report or
  stop, with operator pauses/interventions recorded separately.

Review reports blind to agent/configuration where practical. Keep evaluator notes,
adjudications and any future hidden truth separate from agent-facing artifacts. Do not
create, edit, expose, or tune against challenge ground truth. Report all four runs,
including failures, zero findings, unavailable metrics and protocol deviations. Treat
results as diagnostic observations for the next practical correction, not as a formal
comparative benchmark or evidence of real-world improvement.
