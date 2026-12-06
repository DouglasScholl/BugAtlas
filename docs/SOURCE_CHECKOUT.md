# How to Install BugAtlas

> For the current wheel/sdist installation, Codex skill defaults, legacy migration, and
> Windows upgrade procedure, use the detailed [Installation guide](INSTALLATION.md). This
> page describes the source-checkout developer workflow.

BugAtlas is available through a private GitHub repository and private CI build artifacts.
You need repository access to clone or download those artifacts. There is no public package
registry installation.

## Requirements

- Windows 10/11, a current Linux distribution, or macOS. The hosted package matrix covers all three platforms; see [Windows CI findings](WINDOWS_CI.md) for current status. The code uses Python's standard `sqlite3` module and SQLite FTS5 for the index.
- Git with access to `DouglasScholl/BugAtlas`.
- Python 3.12 or newer and uv 0.13.9 (the version used for the locked project environment).
- For browser exploration: Node.js 20 or newer and npm/npx, plus a supported browser installed by Playwright MCP as prompted.
- An MCP-compatible agent. A model-provider account is managed by the agent host, not BugAtlas.

BugAtlas MCP does not require browser access. Playwright MCP is optional and should only be used against a system you are allowed to test.

## Install Git, Python, and uv

Use the official installers for your operating system:

- Python: [python.org downloads](https://www.python.org/downloads/)
- uv: [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/)
- Git: [git-scm.com](https://git-scm.com/downloads)
- Node.js: [nodejs.org](https://nodejs.org/en/download) (only needed for Playwright MCP)

You can install uv and let it download the managed Python runtime:

**Windows PowerShell**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
uv python install 3.12
winget install --id Git.Git -e
```

Open a new terminal after the installers if `uv` or `git` is not found. If `winget` is unavailable, install Git from [git-scm.com](https://git-scm.com/downloads).

**Linux and macOS**

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
```

Install Git with your operating system's package manager. On Debian or Ubuntu, use `sudo apt-get update && sudo apt-get install git`; on macOS, `xcode-select --install` opens Apple's command-line tools installer. Install Node.js 20 or newer from [nodejs.org](https://nodejs.org/en/download) only when using Playwright MCP.

Check the installed tools:

**Windows PowerShell**

```powershell
git --version
uv --version
uv run --python 3.12 python --version
node --version
npx --version
```

**Linux or macOS**

```sh
git --version
uv --version
uv run --python 3.12 python --version
node --version
npx --version
```

Node and npx checks may be skipped when you only need BugAtlas knowledge tools.

## Minimal installation from the private repository

Clone using your normal GitHub sign-in (SSH or HTTPS credential manager). Do not put a personal access token in the clone URL or agent configuration.

**Windows PowerShell**

```powershell
git clone https://github.com/DouglasScholl/BugAtlas.git
Set-Location BugAtlas
uv sync --locked
uv run --locked bugatlas knowledge validate
```

**Linux or macOS**

```sh
git clone https://github.com/DouglasScholl/BugAtlas.git
cd BugAtlas
uv sync --locked
uv run --locked bugatlas knowledge validate
```

`uv sync --locked` creates a project-local virtual environment, installs the locked runtime and development dependencies, and installs BugAtlas from this checkout. The runtime dependencies are `markdown-it-py`, the official Python MCP SDK, Pydantic, and PyYAML. SQLite comes from Python's standard library. The YAML knowledge catalog and Agent Skills are source files in the checkout, not wheel package data.

### Developer installation

The same checkout is the developer path. It adds tests, linting, formatting, and type checking in the locked environment:

```sh
uv sync --locked
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy src
```

On Windows PowerShell, the commands are identical. Run them from the `BugAtlas` directory.

### Why not `uvx` or `pipx`?

The current wheel contains the Python package and CLI entry point, but it does not bundle the source catalog, combination-rule YAML, or portable skills. Most CLI and MCP workflows therefore need the checkout path. `uvx`/`pipx` would install the executable without making these companion files available at the expected relative paths. BugAtlas does not claim a one-command wheel-only install yet. Do not install it from PyPI: no PyPI release is available.

## Install the Agent Skills

Copy each desired complete skill folder, including `SKILL.md`, `references/`, and `assets/`, to the host's skill directory. Use one copy per chosen installation scope.

For Codex user skills, the documented shared directory is `~/.agents/skills/` (Windows: `$HOME\.agents\skills`). In PowerShell, from the BugAtlas checkout:

```powershell
$skills = Join-Path $HOME ".agents\skills"
New-Item -ItemType Directory -Force $skills | Out-Null
Copy-Item -Recurse -Force .\skills\* $skills
uv run --locked bugatlas skills validate --skill (Join-Path $skills "exploratory-testing")
```

On Linux/macOS:

```sh
mkdir -p "$HOME/.agents/skills"
cp -R skills/* "$HOME/.agents/skills/"
uv run --locked bugatlas skills validate --skill "$HOME/.agents/skills/exploratory-testing"
```

For project-only discovery, copy the folders to the client's documented project skill directory instead. The client guides list paths and behavior. Start a new agent conversation or refresh the client after copying, then ask it to list or activate `exploratory-testing`. To uninstall, remove only the BugAtlas skill folders you copied. See [all skill installation notes](../skills/README.md).

The parent-path `--root` form validates the full six-skill suite and expects the six BugAtlas directories to be present. When a client folder also contains unrelated skills, validate one BugAtlas folder at a time with `--skill` as shown above.

## Initialize the knowledge index and session storage

The index is derived from the YAML catalog and can be rebuilt at any time. Its default location is a user cache. For a visible check, create it inside the checkout:

```sh
uv run --locked bugatlas index build --index ./.bugatlas/index.sqlite3
uv run --locked bugatlas index validate --index ./.bugatlas/index.sqlite3
```

The session database is separate and initialized lazily on the first session operation that writes. Its default path uses `%LOCALAPPDATA%\bugatlas\sessions.sqlite3` on Windows, `$XDG_DATA_HOME/bugatlas/sessions.sqlite3` on Linux/macOS when set, or `~/.local/share/bugatlas/sessions.sqlite3`. Set `BUGATLAS_SESSION_STORE` to use a specific writable path. Do not point both databases at the same file. Session records are local plaintext; keep the folder access restricted and record only sanitized evidence handles.

## Configure MCP

Follow [Codex](agents/codex.md), [Claude Code](agents/claude-code.md), [Cursor](agents/cursor.md), or [generic MCP](agents/generic-mcp.md). All BugAtlas entries must launch with the checkout as working directory because the default catalog path is relative to `knowledge/`. BugAtlas rebuilds an absent or stale index on startup. A persistent-session database is not created until a session tool writes its first record.

Playwright MCP currently documents Node.js 20 or later and an `npx` launch. Keep its MCP entry separate from BugAtlas. The complete example in each integration guide uses Playwright's isolated browser mode. The exact Playwright package version is intentionally unpinned in the minimal example; for repeatable evaluation, pin a tested version and record it.

## Verify the installation

From the checkout:

```sh
uv run --locked bugatlas --help
uv run --locked bugatlas knowledge stats
uv run --locked bugatlas skills validate
uv run --locked bugatlas index status
```

The MCP demo creates a temporary index, negotiates STDIO, discovers and calls tools, and generates a hypothesis. The session demo writes a charter and finding, reconnects in a second process, recovers its checkpoint, checks coverage, and creates a report.

**Windows PowerShell**

```powershell
uv run --locked python scripts/demo-mcp.py --smoke --output "$env:TEMP\bugatlas-mcp-smoke.json"
uv run --locked python scripts/demo-sessions.py --output "$env:TEMP\bugatlas-session-smoke.json"
```

**Linux and macOS**

```sh
uv run --locked python scripts/demo-mcp.py --smoke --output /tmp/bugatlas-mcp-smoke.json
uv run --locked python scripts/demo-sessions.py --output /tmp/bugatlas-session-smoke.json
```

See this task's verification report for commands actually executed and their results.

## Update BugAtlas

Run these commands from the checkout. Save local work before switching revisions.

```sh
git pull --ff-only
uv sync --locked
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas skills validate
```

Restart the agent host after updating. Re-copy updated skill folders if you installed skills into a separate user or project directory. Existing session databases are migrated by the session store when opened; back up important local data before upgrading.

## Uninstall

1. Remove BugAtlas and Playwright entries you added from the agent configuration.
2. Remove the BugAtlas skill folders copied to user or project skill directories.
3. Delete the BugAtlas checkout and its `.venv` if you no longer need them.
4. If you also want to erase local history, remove the configured session database and its containing directory. This permanently deletes those sessions. The derived index can be deleted independently and will be rebuilt when needed.

## Troubleshooting

See [Troubleshooting](troubleshooting.md) for Python, permissions, catalog paths, MCP startup, tool discovery, sessions, and Playwright issues.
