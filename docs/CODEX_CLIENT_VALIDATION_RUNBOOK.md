# Codex client validation runbook (Windows first)

This procedure uses the official Codex CLI with an installed BugAtlas wheel, a temporary
workspace, a project-local copy of Skills, and isolated SQLite paths. It does not edit
the operator's existing `~/.codex/config.toml` or existing Skills. Use the same client
version and package SHA for every recorded attempt. The accompanying
[`evaluation/imp-042/client-prompt.md`](../evaluation/imp-042/client-prompt.md) is the
only task prompt supplied to the evaluated agent. Keep
[`evaluation/imp-042/EVALUATOR_ONLY.md`](../evaluation/imp-042/EVALUATOR_ONLY.md) with
the evaluator; never copy it into the temporary workspace or prompt.

## Prerequisites

- Windows 10/11 with PowerShell 7, Python 3.12+, `uv`, Git and Codex CLI installed.
- A Codex CLI login already usable by the operator. This runbook does not copy or move
  authentication files. If the client cannot initialize under its normal filesystem
  policy, stop and record the block.
- A clean, private BugAtlas checkout of the reviewed IMP-042 branch / PR #45, based on
  confirmed PR #44 merge `72af46b8c95f20356a18b8a0d68234e0156d626a`. Verify the checked
  out commit against the approved PR head before building; the confirmed base alone does
  not contain the IMP-042 runbook or runner.
- Browser step only: a locally available Chromium/Playwright MCP version and the
  instrumented STDIO route described under [browser accounting](#browser-accounting).
  Do not connect to corporate or historical pilot targets.

## Build, install and verify the distribution

Run in PowerShell from the reviewed checkout:

```powershell
$ErrorActionPreference = 'Stop'
$Repo = (Get-Location).Path
$RunRoot = Join-Path $env:TEMP ('BugAtlas-IMP042-' + [guid]::NewGuid().ToString('N'))
$InstallRoot = Join-Path $RunRoot 'distribution'
$ClientRoot = Join-Path $RunRoot 'client-workspace'
New-Item -ItemType Directory -Force $RunRoot, $ClientRoot | Out-Null
$ConfigRoot = Join-Path $RunRoot 'config'
$CacheRoot = Join-Path $RunRoot 'cache'
$DataRoot = Join-Path $RunRoot 'data'
$LogRoot = Join-Path $RunRoot 'logs'
$SessionDb = Join-Path $DataRoot 'sessions.sqlite3'
$TelemetryDb = Join-Path $DataRoot 'telemetry.sqlite3'
New-Item -ItemType Directory -Force $ConfigRoot, $CacheRoot, $DataRoot, $LogRoot | Out-Null
$env:BUGATLAS_CONFIG_DIR = $ConfigRoot
$env:BUGATLAS_CACHE_DIR = $CacheRoot
$env:BUGATLAS_DATA_DIR = $DataRoot
$env:BUGATLAS_LOGS_DIR = $LogRoot
$env:BUGATLAS_SESSION_STORE = $SessionDb
$env:BUGATLAS_TELEMETRY_STORE = $TelemetryDb

git rev-parse HEAD
uv sync --locked
uv build --wheel --clear --out-dir dist
$Wheels = @(Get-ChildItem (Join-Path $Repo 'dist') -Filter 'bugatlas-*.whl')
if ($Wheels.Count -ne 1) { throw 'Expected exactly one BugAtlas wheel.' }
$Wheel = $Wheels[0].FullName
py -3.12 -m venv $InstallRoot
$Python = Join-Path $InstallRoot 'Scripts\python.exe'
$BugAtlas = Join-Path $InstallRoot 'Scripts\bugatlas.exe'
& $Python -m pip install $Wheel
& $Python -c "import importlib.metadata, pathlib, bugatlas; print('version=', importlib.metadata.version('bugatlas')); print('module=', pathlib.Path(bugatlas.__file__).resolve())"
& $BugAtlas doctor
```

Record the wheel filename, SHA-256, metadata version and module path. The module path
must be inside `$InstallRoot`, outside the checkout. All BugAtlas writes from `doctor`
and the MCP server are directed under `$RunRoot`.

## Install Skills only into the temporary client workspace

```powershell
$SkillRoot = Join-Path $ClientRoot '.agents\skills'
& $BugAtlas skills list
& $BugAtlas skills install --client codex --destination $SkillRoot --dry-run
& $BugAtlas skills install --client codex --destination $SkillRoot
& $BugAtlas skills validate
$ExpectedSkills = @('exploratory-testing','context-analysis','bug-discovery','edge-case-analysis','bug-investigation','bug-reporting')
foreach ($Name in $ExpectedSkills) {
    if (-not (Test-Path (Join-Path $SkillRoot "$Name\SKILL.md"))) { throw "Missing installed Skill: $Name" }
}
Get-ChildItem $SkillRoot -Filter SKILL.md -Recurse | Select-Object FullName
$TargetRoot = Join-Path $ClientRoot 'target'
Copy-Item (Join-Path $Repo 'evaluation\imp-042\target') $TargetRoot -Recurse
```

The dry run must resolve to the new empty `$SkillRoot`. Do not install over an existing
directory, migrate a legacy Skill, or use the user's global `~/.agents/skills` path.
Codex CLI discovers project Skills under the temporary workspace's `.agents/skills`.

## Isolated stores and effective MCP configuration

Every store is under `$RunRoot`; the session and telemetry database paths are distinct.

For the MCP server, use the installed executable and pass settings as per-run Codex
overrides. `-c` values are in-memory configuration for that CLI invocation; do not run
`codex mcp add` and do not edit the user's config file. TOML strings use forward-slash
paths to avoid Windows escape ambiguity:

```powershell
$TomlQuote = { param([string]$Value) '"' + $Value.Replace('\','\\').Replace('"','\"') + '"' }
$BugAtlasToml = & $TomlQuote $BugAtlas
$SessionToml = & $TomlQuote $SessionDb
$TelemetryToml = & $TomlQuote $TelemetryDb
$ConfigToml = & $TomlQuote $ConfigRoot
$CacheToml = & $TomlQuote $CacheRoot
$DataToml = & $TomlQuote $DataRoot
$LogsToml = & $TomlQuote $LogRoot
$McpOverride = "mcp_servers.bugatlas={command=$BugAtlasToml,args=[`"mcp`",`"serve`"],env={BUGATLAS_SESSION_STORE=$SessionToml,BUGATLAS_TELEMETRY_STORE=$TelemetryToml,BUGATLAS_CONFIG_DIR=$ConfigToml,BUGATLAS_CACHE_DIR=$CacheToml,BUGATLAS_DATA_DIR=$DataToml,BUGATLAS_LOGS_DIR=$LogsToml}}"
codex --version
codex mcp list
```

`codex mcp list` reports the user's currently configured servers and is read-only; do not
publish its full output if it reveals unrelated local paths. During evaluation, start a
fresh, ephemeral CLI session from `$ClientRoot` with `--ignore-user-config`, the one
`-c $McpOverride`, and the prompt file. The override supplies BugAtlas while ignoring
existing user MCP settings. Keep the normal Codex authentication store; `--ephemeral`
prevents saving the evaluation conversation. Do not copy credentials into `$RunRoot`.

```powershell
$Prompt = Get-Content (Join-Path $Repo 'evaluation\imp-042\client-prompt.md') -Raw
$RunLog = Join-Path $LogRoot 'codex-client-events.jsonl'
codex exec --json --ephemeral --ignore-user-config --sandbox workspace-write -C $ClientRoot -c $McpOverride $Prompt | Tee-Object -FilePath $RunLog
if ($LASTEXITCODE -ne 0) { throw "Codex client returned $LASTEXITCODE; preserve the failure evidence." }
```

Before evaluation, independently record which tools the model-facing Codex session
actually lists. The SDK reference expects the four high-level names
`start_exploration`, `explore_next`, `record_outcomes`, and `finish_exploration`; the
server also offers other MCP tools. Record the client-visible total, names, meaningful
input fields, and how it presents the nested `request` object. An SDK `tools/list`
capture is useful as a comparison, not evidence of Codex exposure.

## Autonomous start and workflow evaluation

Use the supplied prompt verbatim. Do not add a prepared request, example payload, expected
defect location, expected fixture outcome, repair instructions, or an operator-suggested
call. Ask the model to report the tools and input fields it sees, then independently
construct and submit its own start request. If it asks for payload assistance, record the
autonomous attempt as assisted and do not erase the original rejected call.

After the autonomous start measurement is complete, a separate authorized scripted
capability pass may explicitly request spontaneous registration, standard/compact
profiles, resume, diagnostic correction, and finish. Label this directed capability
check as scripted/assisted; do not report it as spontaneous agent discovery.

For the blind workflow pass, start the copied local fixture and use
[`workflow-prompt.md`](../evaluation/imp-042/workflow-prompt.md) with the returned session
ID. A new `codex exec` is a new evaluated agent; substitute the observed session ID in
the prompt and do not reuse a guessed or evaluator-supplied start payload. Check that port
8765 is free first; if it is not, choose an unused loopback port and update only the
public URL in the continuation prompt.

```powershell
$Port = 8765
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Port $Port is already in use; choose a free loopback port." }
$FixtureOut = Join-Path $LogRoot 'fixture.stdout.log'
$FixtureErr = Join-Path $LogRoot 'fixture.stderr.log'
$FixtureProcess = Start-Process -FilePath $Python -ArgumentList @('-m','http.server',"$Port",'--bind','127.0.0.1','--directory',$TargetRoot) -PassThru -RedirectStandardOutput $FixtureOut -RedirectStandardError $FixtureErr
Start-Sleep -Seconds 2
Invoke-WebRequest "http://127.0.0.1:$Port/" -UseBasicParsing | Select-Object -ExpandProperty StatusCode
```

The server must return HTTP 200 from loopback before connecting the browser tool. It has
no external routes or backend. Stop only `$FixtureProcess` when the run ends.

```powershell
$SessionId = Read-Host 'Enter the session ID actually returned by the autonomous start'
if ($SessionId -notmatch '^SES-[0-9a-f]{32}$') { throw 'Use only the observed BugAtlas session ID.' }
$WorkflowPrompt = Get-Content (Join-Path $Repo 'evaluation\imp-042\workflow-prompt.md') -Raw
$WorkflowPrompt = $WorkflowPrompt.Replace('existing ParcelDesk Sandbox exploration session that you started', "existing BugAtlas session $SessionId for ParcelDesk Sandbox")
$WorkflowLog = Join-Path $LogRoot 'codex-workflow-events.jsonl'
codex exec --json --ephemeral --ignore-user-config --sandbox workspace-write -C $ClientRoot -c $McpOverride $WorkflowPrompt | Tee-Object -FilePath $WorkflowLog
if ($LASTEXITCODE -ne 0) { throw "Codex client returned $LASTEXITCODE; preserve the failure evidence." }
```

Record for each pass: Codex version, wheel SHA/version, prompt digest, visible tool list,
session ID/revision if any, physical BugAtlas calls, accepts/rejects, diagnostics read,
recovery attempts, operator interventions, low-level fallbacks, and persisted final
state. Compare the independently counted BugAtlas physical dispatches with telemetry
rows. Retain IMP-040 snapshot semantics: a finish response excludes its in-flight event;
a later checkpoint can observe it. Null SDK-created error response sizes remain
unavailable. Do not estimate tokens, cost or browser calls from JSON byte size.

## Browser accounting

The benchmark-only proxy and its exact Windows configuration are documented in the
[independent browser accounting guide](../benchmark/browser_accounting/README.md).
Before Pilot 05 browser use, run its SDK calibration, then verify the real Playwright
MCP route directly on the operator's Windows machine. Apply the same proxy route and
Playwright version in all three arms. Keep accounting logs outside the evaluated agent
workspace and verify the existing isolation prevents agent access; stop if it does not.
Do not change global Codex configuration.

The proxy observes one physical call for each `tools/call` request it receives, before
forwarding. Initialization and `tools/list` are not counted. Its proxy-generated event
ID distinguishes repeated physical calls. Retry intent is unknown unless the controlled
harness independently identifies it. No automatic retry or request timeout is added.
Only explicit timeout evidence is classified as a timeout; client cancellation,
disconnection, downstream termination, transport failure and unresolved completion stay
distinct. Internal browser-server operations and calls rejected by the host before the
proxy are outside the measured count.

Use the documented reconciliation command at the end of every arm run. Do not use its
total as a denominator unless `measurement_status` is `valid` and
`measurement_complete` is true. Preserve incomplete/corrupt logs as invalid evidence and
do not silently discard calls. Keep the protocol's 120 physical browser-call ceiling,
arms, thresholds and adjudication rules unchanged. The synthetic calibration does not
authorize Pilot 05 or satisfy actual Codex Desktop validation.

BugAtlas telemetry cannot supply this counter. The server observes only BugAtlas MCP
dispatches, not browser-tool calls. A Codex self-report, browser history, page requests,
or successful-call-only log is not an independent physical invocation count.

## Safe evidence collection

- Save only the synthetic prompt, version numbers, tool names and public field names,
  redacted Codex event metadata, sanitized diagnostics, MCP result summaries without
  fabricated byte estimates, SQLite table counts, and the final synthetic checkpoint.
- Keep local Codex JSONL and temporary databases private to `$RunRoot`; their content
  may include the prompt and synthetic application details. Do not attach raw logs to a
  PR without review.
- Do not collect authentication files, unrelated MCP configuration, environment dumps,
  browser arguments, real page data or host secrets. Do not enable debug modes that dump
  request/response bodies.
- Count calls from the client/proxy boundary and reconcile with the BugAtlas telemetry
  database. Keep external counts, server events, recovery attempts, and agent-reported
  numbers in separate fields.

## Cleanup and rollback

When evidence has been reviewed, stop the local fixture and Codex session. Inspect the
temporary root before removal:

```powershell
Get-ChildItem $RunRoot -Force -Recurse | Select-Object FullName
```

Remove only the unique `$RunRoot` created for this procedure after preserving approved
sanitized results. Do not uninstall or overwrite any pre-existing BugAtlas installation,
Skill, Codex configuration, or unrelated user data. No global rollback is needed because
this procedure makes no global configuration changes. When continuing in the same
PowerShell process, clear only the temporary BugAtlas overrides:

```powershell
'BUGATLAS_CONFIG_DIR','BUGATLAS_CACHE_DIR','BUGATLAS_DATA_DIR','BUGATLAS_LOGS_DIR','BUGATLAS_SESSION_STORE','BUGATLAS_TELEMETRY_STORE' | ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
```

## Portable notes

On macOS/Linux, use `python3.12 -m venv`, the environment's `bin/bugatlas`, forward-slash
temporary paths, and the same explicit session/telemetry store separation. Keep Skill
installation in a new project `.agents/skills` directory. Use the project's existing
Codex TOML `mcp_servers` conventions; for CLI trials, per-run `-c` overrides and
`--ignore-user-config` preserve the global config. If the host cannot keep its MCP
configuration and data isolated, stop and record the limitation rather than modifying
the global config.
