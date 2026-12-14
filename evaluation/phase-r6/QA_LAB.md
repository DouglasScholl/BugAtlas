# R6 residential QA Lab

Use the product from main at `2626ba3f39aaed72fc9ff6d7ff04aa362e79a235` (includes #64 and #65). Use the four Python acceptance scripts from draft #60 at `67032a8a69b617a8fe5207ce326067bf31eac041`. Keep the product and the verifier separate. The supplied wheel SHA-256 is `dc30ac877fbdb5837e6e5ef91bdc583013aa6558ae2c9a7628ed2600ea183a34`. Rebuilds may differ in packaging metadata. Verify the source revision in all cases.

## Preconditions

Use an authorized residential host with working model access, a subscription login, no API keys, Python 3.12, uv, Codex CLI, Chrome and a locally available Playwright MCP executable. Do not retry the blocked Cloud endpoint. Keep the read-only sandbox and existing permissions. Stop on permission failure. Use only the temporary fictional invoice page on loopback, with no real data.

In a fresh directory containing the four scripts and wheel, use PowerShell. Set QA_CHROME to the full local browser executable path. Stop on any failed command or mismatch.

```powershell
$rev = '2626ba3f39aaed72fc9ff6d7ff04aa362e79a235'
$wheel = 'bugatlas-0.1.0.dev0-py3-none-any.whl'
if ((Get-FileHash $wheel -Algorithm SHA256).Hash -ne 'dc30ac877fbdb5837e6e5ef91bdc583013aa6558ae2c9a7628ed2600ea183a34') { throw 'Wheel mismatch' }
uv venv --python 3.12 .qa
$v = (Resolve-Path .qa).Path
$py = Join-Path $v 'Scripts/python.exe'
uv pip install --python $py $wheel
$common = @('--venv', $v, '--chrome', $env:QA_CHROME)
$gate = $common + @('--expected-revision', $rev, '--timeout', '600')
& $py -I real_agent_gate_web.py @gate --preflight-only
& $py -I playwright_preflight.py @common --codex (Get-Command codex).Source --report preflight.json
```

Inspect preflight.json. Require only the two active project Skills qa-exploration and bugatlas-routine, five BugAtlas tools, working filter and pagination, and a rejected second origin. At the start of each turn verify get_catalog_info reports routine, routine-2 and the pinned revision. Do not count preflight actions as pilot evidence.

## Two separate turns

Stop each at 15 Playwright calls including failures or 600 seconds, whichever occurs first. Monitor calls live through the authorized host if available. The verifier checks the call count after the turn. Do not run unattended if the limit cannot be enforced. Preserve each report separately. Stop if the host blocks access.

A uses the prepared single-line authorization. Require a functional relationship, calculation or transition. Keep the fixture source, expected results and prior reports away from the agent.

```powershell
& $py -I real_agent_gate_web.py @gate --report A.json
```

B uses ordinary paragraphs with the same permissions and prohibition. Only the prompt changes in this process. The model-free reference stays intact. No assembled request is given to the agent.

```powershell
$pilotB = @'
import runpy
g = runpy.run_path("real_agent_gate_web.py")
main = g["main"]
authorization = """Please explore the fictional Invoice page in this local lab. You may list invoices, filter them by status and move between pages.

You may also create an invoice using fictional values. Do not delete anything."""
main.__globals__["PROMPT"] = g["PROMPT"].replace("{declaration}", authorization)
raise SystemExit(main())
'@
$pilotB | & $py -I - @gate --report B.json
```

For each report, inspect the real interaction and check an invariant, calculation or transition against observed evidence. Count calls, refusals and corrections. Require a matching executed outcome and observation in the persisted completed session. A defect is optional. Redact sensitive data before publishing. Keep draft #60 open until practical acceptance and independent review of its final head.

## ADR 0042

Items 1 and 3 retain installer and migration evidence from R6. Item 2 has prior host discovery evidence and integrated STDIO verification. Reconfirm discovery on the residential host. Item 5 includes the integrated rollback to pre-R3. Item 4 remains blocked pending real acceptance. Keep legacy as default and R7 suspended.
