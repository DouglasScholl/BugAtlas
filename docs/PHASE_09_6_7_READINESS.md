# Phase 09.6.7 practical readiness report

## Decision

The merged implementation at `8ef76060431eca7e05400f187f1a466b3a8eb3f1` is ready
for an operator-led setup check. It is **not** evidence of Codex Desktop compatibility
or improved real-world defect discovery. Do not start Pilot 05 or the formal benchmark
from this report.

## Verified technical readiness

The Linux checkout was synchronized from `origin/main` at the exact merge commit above.
On CPython 3.12.14, the complete suite passed **453 tests in 333.13 seconds at 89%
coverage**. Catalog validation reported 114 patterns and 26 heuristics; 32 rules, six
Skills, 52 Skill scenarios across 11 dimensions, package-resource synchronization, and
the hypothesis smoke passed. Ruff, formatting (296 files), strict Mypy (47 files),
template validation, and the 722-path case-collision scan passed. The official MCP
SDK 1.30.0 STDIO smoke passed.

The existing package scripts built and validated a 445,856-byte wheel and a 290,362-byte
source archive. The isolated outside-checkout smoke passed for both, including doctor,
index, session, Skills, MCP/SDK, `uv tool install`, and `uvx`. A separate isolated Linux
tool install/reinstall passed; `doctor` passed with writable temporary storage paths;
the six Skills dry-run, install, and repeat-install/update passed in a temporary
destination. The exact commands are recorded in
[TASK-046](agents/TASKS.md#task-046--integrated-validation-and-practical-readiness).
SDK checks establish server protocol behavior only; the operator must verify client
behavior in the actual Codex Desktop installation.

The supported installation route is the private wheel produced by the validated
revision's distribution workflow, or a private source checkout for development. The
existing [English installation guide](INSTALLATION.md) and
[Brazilian Portuguese guide](INSTALACAO.md) describe both Windows PowerShell and Linux
commands. The Cloud task exercised Linux only. Windows execution, Codex Desktop loading,
and host-side Playwright wiring require an operator machine.

## Operator setup checklist

1. On Linux or Windows, use Python 3.12+, Git access to the private repository, and
   uv 0.13.9+. Use the wheel from a successful distribution artifact for the validated
   commit when one exists. This task observed no hosted runs/artifacts for the merge SHA;
   if none is available, check out that exact private revision and build with
   `uv sync --locked` then `uv build --clear --out-dir dist`.

   Linux update from a downloaded wheel:

   ```sh
   uv tool install --reinstall --from "$HOME/Downloads/bugatlas-0.1.0.dev0-py3-none-any.whl" bugatlas
   bugatlas doctor
   ```

   Windows PowerShell update from a downloaded wheel:

   ```powershell
   $wheel = "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
   uv tool install --force --from $wheel bugatlas
   bugatlas doctor
   ```

   For a developer checkout, use `uv sync --locked` and
   `uv run --locked bugatlas doctor`.
2. Install/update all six skills with `bugatlas skills list`, then
   `bugatlas skills install --client codex --dry-run` and repeat without
   `--dry-run`. Review the printed destination and changes before applying. Repeat the
   install after each BugAtlas update; the managed installer updates owned files and
   preserves local edits.
3. Add this server to the existing Codex Desktop MCP configuration, preserving other
   entries, then restart Codex Desktop:

   ```toml
   [mcp_servers.bugatlas]
   command = "bugatlas"
   args = ["mcp", "serve"]
   ```

   Use the client's current configuration location (see [Codex setup](agents/codex.md)).
   On Windows, prefer the `bugatlas` command on `PATH`; if needed, use the absolute
   executable path with forward slashes in TOML.
4. Ask Codex to list available MCP tools and confirm BugAtlas tools are visible. In a
   terminal, `bugatlas doctor --format json` checks the local install and data stores,
   while `bugatlas mcp serve` starts the STDIO server. Only an actual Codex Desktop
   session verifies client connectivity; neither command proves that alone.
5. Follow [Getting Started](getting-started.md) to authorize a dedicated fictional or
   disposable target, fixed scope, exclusions, test account, stop condition, and browser
   interaction budget. Start one session, explore only visible behavior, record
   sanitized evidence and outcomes, then generate and review the session report.
6. Collect the generated report and session ID/revision. Collect BugAtlas's local
   server-observed MCP telemetry separately from host-reported browser counts and any
   agent-reported measures; preserve unavailable values as unavailable. See
   [Telemetry](TELEMETRY.md) and the [browser accounting guide](../benchmark/browser_accounting/README.md).
   Keep raw reports and browser accounting logs in the operator's approved local
   storage boundary, outside the evaluated agent's readable workspace.

## Practical diagnostic comparison

The minimal, future-only four-run comparison is specified separately in
[`benchmark/PRACTICAL_DIAGNOSTIC.md`](../benchmark/PRACTICAL_DIAGNOSTIC.md). It uses the
fictional Almost Works app in Blind Mode, never reveals challenge materials, and keeps
all app, task, account, model, browser and budget conditions matched. No agent trial was
run in this Cloud task. This diagnostic remains separate from the frozen formal
benchmark and does not change its protocol, truth, thresholds, or readiness criteria.

## Blocking defects, limitations and readiness gates

**Blocking technical defects:** none found by the completed Linux regression, protocol,
catalog, Skill, package and distribution checks. **Operator gates:** Windows installation
and update, Codex Desktop MCP loading, and actual Playwright MCP proxy compatibility
remain unverified locally and block Pilot 05 start until the operator records evidence.

The known non-blocking implementation/evaluation limits are:

- Contextual applicability metadata currently covers the 12 recently added patterns;
  the other catalog records do not yet carry that metadata.
- Measured fictional scenarios showed serialized response-size increases of
  31.5–44.3%. These are byte counts, not tokenizer measurements or actual token usage.
- Independent human semantic review of catalog guidance is pending.
- Synthetic evaluations do not establish real-world defect-discovery improvements.
- Windows local execution and actual Codex Desktop / Playwright MCP compatibility still
  require operator verification.

The initial environment-default cache and data paths were read-only; installation and
doctor checks passed after pointing caches and data to writable workspace/temporary
paths. This is an execution-environment constraint, not evidence of a product installation
defect. No Windows host commands ran in this Cloud task. Pilot 05 remains
**PENDING** until the operator completes the real-client and independent browser-counter
gates in [its readiness checklist](PILOT_05_READINESS.md). The formal benchmark remains
**NO-GO** under its existing safeguards, including external frozen ground truth,
independent adjudication, controls, and independent review.

## Development freeze

After this phase, prioritize practical testing and correct only failures or measured
inefficiencies observed there. Defer Inspector, graphical UI, Knowledge Packs,
multi-agent orchestration, continuous monitoring, and speculative architecture changes.
Do not add catalog entries, MCP tools, Skills, planners, or runtime dependencies without
evidence from practical use.
