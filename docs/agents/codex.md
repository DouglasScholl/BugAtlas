# OpenAI Codex

> **Normal installation:** `BugAtlas-Setup.exe` or `bugatlas-install.sh` installs the Skills
> and adds the Codex MCP entry for you (see [installation](../INSTALLATION.md)). The manual
> steps below are for source checkouts and manual wheel installs.

This is the recommended first host. Codex MCP configuration uses TOML in `~/.codex/config.toml`; skills are discovered from `~/.agents/skills/` or a project `.agents/skills/` folder. This setup syntax was checked against current Codex documentation. A live Codex host connection and skill activation have not yet been tested for this repository.

## Install skills

Install from a source checkout or the private package. The Codex user-level directory defaults
to `~/.agents/skills`; preview and install with the BugAtlas CLI:

**PowerShell**

```powershell
$skills = Join-Path $HOME ".agents\skills"
uv run --locked bugatlas skills install --client codex --dry-run
uv run --locked bugatlas skills install --client codex
uv run --locked bugatlas skills validate --skill (Join-Path $skills "exploratory-testing")
```

**Linux/macOS**

```sh
uv run --locked bugatlas skills install --client codex --dry-run
uv run --locked bugatlas skills install --client codex
uv run --locked bugatlas skills validate --skill "$HOME/.agents/skills/exploratory-testing"
```

Use `--destination <directory>` to override the default. For other clients, set their documented directory explicitly. A migration from older BugAtlas folders requires `--migrate-legacy`; preview with `--dry-run` before authorizing it. Do not flatten each skill: its `SKILL.md`, references, and assets must remain together.

## Register BugAtlas and Playwright MCP

Open `~/.codex/config.toml` (PowerShell: `notepad $HOME\.codex\config.toml`; macOS: `open -e ~/.codex/config.toml`). Merge these complete server entries into existing configuration; preserve other settings. Change the example path to the absolute BugAtlas checkout path. TOML paths use forward slashes on all platforms.

```toml
[mcp_servers.bugatlas]
command = "uv"
args = ["--directory", "C:/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio"]

[mcp_servers.playwright]
command = "npx"
args = ["-y", "@playwright/mcp", "--isolated"]
```

Example Linux/macOS checkout path: `/home/you/src/BugAtlas` or `/Users/you/src/BugAtlas`. The `--directory` option makes uv run from the checkout, where the default `knowledge/` catalog and rules exist. Playwright is optional. Its server requires Node.js 20+ and may ask to install a browser on first run. For repeatable runs, pin a version after choosing and testing it.

## Discover and activate

1. Save the configuration and restart or reload Codex.
2. Ask Codex to list available MCP tools and confirm it sees BugAtlas catalog/search tools and Playwright browser tools. The Python MCP smoke test verifies server behavior but does not verify the Codex host.
3. Ask Codex to activate `exploratory-testing` for a bounded, authorized test of a named application module. For a focused question, it can activate `bug-discovery`, `edge-case-analysis`, `bug-investigation`, or `bug-reporting` as needed.
4. Ask for a session checkpoint before continuing later. The session MCP tools include `get_test_session`, `get_session_checkpoint`, `get_exploration_coverage`, and `generate_session_report`.

Use [Getting Started](../getting-started.md) for the complete first session and [Prompt Cookbook](../prompt-cookbook.md) for copy-ready requests.

## Troubleshooting

- If neither server appears, check Codex's MCP diagnostics and restart after editing TOML. TOML syntax errors can prevent loading the file.
- If BugAtlas fails at startup, confirm the checkout exists at the configured `--directory` path, `uv sync --locked` completed, and `uv run --locked bugatlas mcp serve` works from that directory.
- If the log reports a missing `knowledge` root, fix the checkout path. Do not point the knowledge index and `BUGATLAS_SESSION_STORE` at the same SQLite file.
- If `npx` is not found, install Node.js 20+ and restart the Codex process so its PATH updates. You can still use BugAtlas retrieval without Playwright.
- If skills do not appear, confirm the folder is named `exploratory-testing`, its `SKILL.md` is directly inside, and all local references were copied. Start a fresh conversation or reload skill discovery.
- When switching computers or accounts, configure the same session database path only if the file is intentionally shared and protected; BugAtlas does not synchronize it.
