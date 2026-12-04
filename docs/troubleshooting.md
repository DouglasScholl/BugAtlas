# Troubleshooting

Run BugAtlas commands from the repository checkout unless you set explicit paths.

## Python, uv, or package install

- **`uv` is not recognized:** install uv using the [official guide](https://docs.astral.sh/uv/getting-started/installation/) and open a new terminal. On Windows, check `uv --version`; on Linux/macOS use `uv --version`.
- **Python version is too old:** install Python 3.12 or newer. Check `py --version` on Windows or `python3 --version` on Linux/macOS.
- **Lockfile error:** run `uv sync --locked` from the checkout and confirm the revision's `uv.lock` is present. Do not remove `--locked` to hide an out-of-sync lockfile.
- **`bugatlas` cannot find the package:** use `uv run --locked bugatlas ...` from the checkout; the command runs in its project environment.
- **Wheel install has no catalog/skills:** this is expected for the current wheel. Use the private source checkout installation. No PyPI release is available.

## Knowledge catalog or SQLite index

- **`knowledge` directory missing:** set the MCP process directory to the BugAtlas checkout (the client configs use `uv --directory <checkout>`). For CLI use, pass `--root <checkout>/knowledge`.
- **Index invalid/stale:** run `uv run --locked bugatlas index build`; then validate with `uv run --locked bugatlas index validate`. The SQLite index is derived and can be rebuilt.
- **FTS5 unavailable:** use the Python selected by uv and check `uv run --locked python -c "import sqlite3; print(sqlite3.sqlite_version); print(sqlite3.connect(':memory:').execute(\"select sqlite_compileoption_used('ENABLE_FTS5')\").fetchone())"`. BugAtlas requires a Python SQLite build with FTS5 enabled.
- **Cannot write the index/session database:** choose a user-owned writable directory. Keep session storage separate from the derived index. On Windows, avoid protected folders. On POSIX, restrict parent directory access.
- **Session database not present yet:** it is created on first session write; there is no separate database-init command. Use `create_test_session` or `bugatlas sessions create`.
- **Session revision conflict:** fetch a fresh checkpoint, verify that the charter still applies, then retry the intended change with the current revision and a new request ID. Only retry the identical request with the same ID when delivery was uncertain.

## MCP connection

- **Server exits immediately:** run the same command in a terminal from the checkout to see errors. Confirm the configured executable and absolute checkout path. BugAtlas uses STDIO; stdout is reserved for MCP protocol messages.
- **No BugAtlas tools appear:** reload the client and check its MCP logs/status. Confirm its PATH can find `uv` and that its process has permission to access the private checkout.
- **The server starts but catalog tools fail:** check that the catalog validates (`uv run --locked bugatlas knowledge validate`) and that the MCP configuration points to the checkout, not just its `.venv`.
- **Tools work but sessions fail:** check the configured session path is writable and not the index path. The database is initialized on the first write.
- **Client config parses but process cannot launch:** paths with spaces must be passed as individual argument array entries. Avoid shell quotes inside JSON/TOML argument values.

## Agent Skills

- **Skill is not listed:** verify `<skills-parent>/<skill-name>/SKILL.md` exists. Copy the whole folder, refresh skill discovery, and start a new agent conversation.
- **Skill links are broken:** do not flatten folders. Validate with `uv run --locked bugatlas skills validate --skill <skill-directory>`.
- **Client activation is uncertain:** ask the client to identify the skill it loaded and follow its host-specific invocation behavior. Skill installation was structurally tested; not all host discovery has been exercised.

## Playwright MCP

- **`npx` is missing:** install Node.js 20 or newer and reopen the agent host.
- **Browser missing:** follow Playwright MCP's prompt or official setup to install a browser for the selected host. No browser download is part of BugAtlas.
- **No browser tools:** check Playwright MCP's startup log separately from BugAtlas. Browser integration is optional; knowledge retrieval works without it.
- **Target changed or navigation leaves the allowed host:** stop browser actions and ask the user to confirm the intended scope. Never continue against a newly reached origin automatically.
