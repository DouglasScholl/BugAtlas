# Independent browser MCP accounting

This is benchmark development tooling outside the BugAtlas runtime package. It runs
between the MCP host and a downstream browser MCP server over STDIO. The proxy forwards
each MCP line unchanged and records only bounded accounting metadata. It is not needed
for normal BugAtlas installation and adds no exploration capability or public BugAtlas
MCP tool.

## Event contract

The append-only UTF-8 JSONL file starts with a session header. Each observed JSON-RPC
`tools/call` request gets one `invocation` record before the proxy writes it downstream.
It receives a random proxy event ID and an HMAC-like per-process salted, one-way request
correlation digest. A separate `forwarding` event follows a successful pipe write. A
separate `completion` event records a safe status and monotonic elapsed nanoseconds when
a downstream response or terminal boundary is observed. Requests still present after
an abrupt process interruption remain visible as unresolved invocation records.

Statuses distinguish success, tool-level error, JSON-RPC error, rejected request,
cancellation, explicitly mapped timeout, transport failure, client disconnection,
downstream termination and unresolved completion. A configured timeout error code is
only used for a controlled harness whose downstream error contract explicitly defines
that code as a timeout. No ordinary forwarding timeout is introduced. An absent
response is not inferred to be a timeout. Repeated calls are separate physical events;
retry intent is not inferred. The harness may separately identify a retry it initiated.
Overlapping reused JSON-RPC IDs cannot be correlated safely and make affected events
unresolved.

Only a fixed allowlist of Playwright tool names is written. Other names become
`unrecognized`. Request IDs are replaced with a process-salted digest. Arguments,
URLs, response bodies, prompts, screenshots, browser state and child stderr are never
persisted. Malformed lines are forwarded without being copied into diagnostics or the
accounting file.

## Reconciliation

```powershell
python -m benchmark.browser_accounting.reconcile 'D:\Runs\Pilot05\browser-accounting.jsonl'
```

The command validates JSONL structure, session header, unique event identities,
completion links and persistence failure marker. It reports total observed physical
calls, forwarded, completed, successful, rejected/failed, cancelled, observed timeout,
unresolved, duplicate identities, persistence failures and measurement validity. A
missing header, corrupt line, duplicate identity, missing/duplicate completion,
unresolved event or persistence failure invalidates/incompletes the measurement. Do
not use any total as a valid benchmark denominator unless `measurement_status` is
`valid` and `measurement_complete` is true.

## Fictional calibration

With the repository's locked development environment:

```powershell
uv sync --locked
uv run --locked pytest -q tests/integration/test_browser_accounting.py
uv run --locked python -m benchmark.browser_accounting.calibrate `
  --output 'D:\Runs\browser-accounting-calibration.json' --repetitions 10
```

The SDK-backed fictional server covers initialization and `tools/list` (not counted),
successful and tool-error results, an independently identified repeated call, a
controlled JSON-RPC timeout error, sensitive markers, concurrent out-of-order
responses, explicit cancellation versus client disconnection, downstream termination,
unknown tools, privacy, reconciliation, persistence failure, incomplete/corrupt logs,
and byte-for-byte forwarding of a 100 KiB response beyond the default asyncio line limit.
The calibration alternates paired control/proxy order and calculates each repetition's
proxy-minus-control latency before summarizing paired differences. It checks schema and
result equivalence and independently requires four calls per journey. It measures only
synthetic local STDIO overhead, not browser or production performance.

## Windows and Codex Desktop operator configuration

Install Python 3.12+ and a pinned, locally available `npx`/Playwright MCP package using
the normal operator process. The proxy itself uses only Python's standard library. The
calibration fixture uses the repository-locked official MCP SDK. Do not add any proxy
dependency to BugAtlas runtime installation.

From the isolated evaluation checkout, prepare an accounting directory outside the
agent project and keep the log private to the operator. Use the existing evaluation
workspace isolation; if that isolation allows the evaluated agent to read the accounting
directory, stop and resolve the boundary within the approved setup before browser use.
Do not expose logs, calibration reports or evaluator-only records in the agent workspace.

Exact direct invocation:

```powershell
$Python = (Get-Command python).Source
$Proxy = (Resolve-Path '.\benchmark\browser_accounting\proxy.py').Path
$RunRoot = Join-Path $env:TEMP ('BugAtlas-Pilot05-' + [guid]::NewGuid().ToString('N'))
$AccountingRoot = Join-Path $RunRoot 'operator-accounting'
New-Item -ItemType Directory -Force $AccountingRoot | Out-Null
$AccountingLog = Join-Path $AccountingRoot 'browser-accounting.jsonl'
& $Python $Proxy --log $AccountingLog -- npx --yes '@playwright/mcp@<PINNED_VERSION>' --browser chromium
```

In the isolated evaluation project's project-local `.codex/config.toml`, set the
Playwright MCP entry to the equivalent of the following. Replace paths with absolute
paths and pin the exact Playwright MCP version. Apply the same Playwright route and
tool inventory to all arms. Configure BugAtlas MCP only for the full BugAtlas arm, per
the existing three-arm method. Keep the 120-call browser ceiling and adjudication method
unchanged.

```toml
[mcp_servers.playwright]
command = 'C:\Python312\python.exe'
args = [
  'D:\checkout\BugAtlas\benchmark\browser_accounting\proxy.py',
  '--log', 'D:\Runs\Pilot05\operator-accounting\browser-accounting.jsonl',
  '--', 'npx', '--yes', '@playwright/mcp@<PINNED_VERSION>', '--browser', 'chromium'
]
```

Do not use `codex mcp add` or edit global Codex configuration. Project-local config may
require the operator to trust/reopen the isolated project. Verify the host-visible
Playwright tools and run a fresh calibration before the browser workflow; calibration
must never use the pilot target. The standalone fixture calibration does not prove that
Codex Desktop loaded this project configuration, that the real Playwright MCP server is
compatible, or that actual browser calls are measured. Directly verify those boundaries
on the Windows operator machine. The actual Codex Desktop autonomous-start validation
remains pending and must not be run from a cloud environment.

After a controlled local browser smoke test, reconcile the independent log:

```powershell
& $Python -m benchmark.browser_accounting.reconcile $AccountingLog
if ($LASTEXITCODE -ne 0) { throw 'Accounting is incomplete or invalid; do not use a denominator.' }
```

An observed `tools/call` request is one physical browser MCP invocation, whether it is
rejected, retried, failed or successful. MCP initialization and `tools/list` do not
consume calls. Internal browser-server operations do not add invocations. Requests that
the host rejects before sending to the proxy are outside its observation boundary and
must not be claimed. Keep BugAtlas MCP dispatches separate. Do not add automatic budget
enforcement; stop at the benchmark's existing 120 physical calls using the established
operator procedure.

Cleanup: close the Codex evaluation session and downstream MCP process, verify the log
status and retain the reviewed artifact with the run record. For rollback, remove only
the project-local Playwright entry and restore the previously recorded isolated
project configuration; do not modify global configuration. Remove the disposable run
directory only after evidence retention is decided. No Pilot 05 work begins based only
on fixture calibration.
