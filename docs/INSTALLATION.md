# Install BugAtlas

BugAtlas needs Python 3.12 or newer. Its wheel contains the complete validated knowledge
catalog and six Agent Skills. Startup discovers them from the installed package, builds a
derived SQLite FTS5 index in the user cache when needed, and opens the persistent session
database in the user data directory. No repository checkout or Playwright installation is
needed for the core MCP server.

## Current private installation

The repository is private and no public package has been published. An authorized
contributor can build artifacts with `uv build`; CI stores private wheel and source archives
for 30 days as `bugatlas-distributions-<commit>`. Download an artifact while signed in to
the private GitHub repository, then install its wheel:

```powershell
uv tool install --from "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl" bugatlas
bugatlas doctor
bugatlas mcp serve
```

The uv tool environment installs BugAtlas and its declared runtime dependencies. The source
archive is available for package-building workflows and can be installed with pip as well.

Other supported local artifact commands:

```powershell
python -m pip install "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
pipx install "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
uvx --from "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl" bugatlas doctor
```

For a source distribution, substitute `bugatlas-0.1.0.dev0.tar.gz`. These local artifact
forms do not require cloning the repository. The existing repository developer workflow
remains `uv sync --locked` followed by `uv run bugatlas ...`.

After an approved public release only, the planned registry commands will be:

```powershell
uv tool install bugatlas
uvx bugatlas mcp serve
```

They are not available from PyPI today. A direct PyPI JSON lookup for `bugatlas` returned
HTTP 404 on 2026-12-04; this is not a reservation or a guarantee that the name will remain
available. Check the normalized project name again before release.

## MCP client configuration

After installing with `uv tool install`, confirm `bugatlas` is on `PATH` (`uv tool update-shell`
can add uv's tool executable directory on supported shells). Add the following entry to
Codex's `~/.codex/config.toml`; merge it into an existing file without removing other
settings:

```toml
[mcp_servers.bugatlas]
command = "bugatlas"
args = ["mcp", "serve"]
```

Windows TOML accepts normal backslashes only when escaped. Prefer the PATH command above.
If an absolute executable path is needed, use forward slashes, for example
`"C:/Users/Ana Silva/AppData/Roaming/uv/tools/bugatlas/Scripts/bugatlas.exe"`.

Claude Code and Cursor use JSON STDIO declarations. Add the `bugatlas` property alongside
existing servers in the client's MCP configuration:

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "bugatlas",
      "args": ["mcp", "serve"]
    }
  }
}
```

For a generic STDIO MCP host, launch command `bugatlas` with arguments `mcp`, `serve`.
Each configuration must preserve existing entries. BugAtlas does not edit client files.
The examples are syntax and discovery guidance; real Codex, Claude Code, and Cursor client
activation has not been exercised in this checkout. The official MCP SDK handshake is tested
in CI.

Playwright MCP is separate and optional. Its official setup currently requires Node.js 20+
and uses `npx @playwright/mcp@latest`; its browser downloads on first use. Add a separate
`playwright` entry if browser interaction is wanted. BugAtlas core does not require Node.js,
Playwright, an AI API key, or network access after installation.

## Skills

Choose and review the destination before installing. The command prints its exact file
operations and supports a dry run:

```powershell
bugatlas skills list
bugatlas skills install --client codex --destination "$HOME\.agents\skills" --dry-run
bugatlas skills install --client codex --destination "$HOME\.agents\skills"
bugatlas skills uninstall --client codex --destination "$HOME\.agents\skills" --dry-run
bugatlas skills uninstall --client codex --destination "$HOME\.agents\skills"
```

The same commands accept `claude-code`, `cursor`, or `generic`. Use an explicit directory:
Codex reads project `.agents/skills/` and user `~/.agents/skills/`; Claude Code reads project
`.claude/skills/` and user `~/.claude/skills/`; Cursor reads project `.agents/skills/` or
`.cursor/skills/` and user `~/.agents/skills/` or `~/.cursor/skills/`. Start a new client
session after installation. This installs portable skill files; host-specific activation was
not tested here.

Each installed skill has a hidden BugAtlas ownership manifest. Repeating install is safe;
managed files update by version, unrelated skills are refused, and removal deletes only
unchanged files recorded as BugAtlas-managed. Locally edited or additional files are retained.
The installer never edits client configuration.

## Diagnostics and storage

Run `bugatlas doctor` or `bugatlas doctor --format json`. The check validates runtime
dependencies, bundled resource schemas and rules, SQLite FTS5, and creates or rebuilds the
derived index and session schema when necessary. It does not print configuration values.
Use `bugatlas index build` to rebuild an index explicitly.

| Data | Default location |
| --- | --- |
| Config | Windows `%LOCALAPPDATA%\BugAtlas\config`; macOS `~/Library/Application Support/BugAtlas/config`; Linux `$XDG_CONFIG_HOME/bugatlas` or `~/.config/bugatlas` |
| Index cache | Windows `%LOCALAPPDATA%\BugAtlas\cache\indexes`; macOS `~/Library/Caches/BugAtlas/indexes`; Linux `$XDG_CACHE_HOME/bugatlas/indexes` or `~/.cache/bugatlas/indexes` |
| Session database | Windows `%LOCALAPPDATA%\BugAtlas\sessions.sqlite3`; macOS `~/Library/Application Support/BugAtlas/sessions.sqlite3`; Linux `$XDG_DATA_HOME/bugatlas/sessions.sqlite3` or `~/.local/share/bugatlas/sessions.sqlite3` |
| Local logs | `logs` directory under the platform data base |

Set `BUGATLAS_CONFIG_DIR`, `BUGATLAS_CACHE_DIR`, `BUGATLAS_DATA_DIR`, or
`BUGATLAS_LOGS_DIR` to override these directories. `BUGATLAS_SESSION_STORE` selects an
explicit database file; `BUGATLAS_ROOT` and `BUGATLAS_INDEX` override catalog and index
locations. Package resources remain read-only. Derived indexes are safe to rebuild.

Session databases are persistent user data. Compatible schema migrations run on open and
never silently delete or replace the database. On the first macOS startup, an existing legacy
database at `~/.local/share/bugatlas/sessions.sqlite3` (or its previous `XDG_DATA_HOME` or
`LOCALAPPDATA` equivalent) is copied with SQLite's backup API to the new Application Support
location. The original is retained as a backup. If both locations contain databases without
a completed migration marker, startup stops with a conflict message; choose a file explicitly
with `BUGATLAS_SESSION_STORE` after backing up both. Back up before upgrades. Uninstalling
BugAtlas or its skill files leaves session history in place.

## Upgrade and uninstall

For a new private wheel, use `uv tool install --reinstall --from <wheel> bugatlas`; for
PyPI only after publication, use `uv tool upgrade bugatlas`. pipx users can run
`pipx upgrade bugatlas` when installed from an index, or install a newly downloaded local
wheel. pip users can run `python -m pip install --upgrade <wheel>`. Update skills with the
same `skills install` command; it detects newer package versions and preserves local edits.

Uninstall with `uv tool uninstall bugatlas`, `pipx uninstall bugatlas`, or
`python -m pip uninstall bugatlas`, according to the installer used. Remove skills separately
with `bugatlas skills uninstall --client <client> --destination <directory>`. Neither action
deletes the session database or cache. The index cache can be removed and rebuilt. Remove
session history only after making an explicit backup and deleting the documented database
file yourself.

The wheel is pure Python and tested locally on Linux with CPython 3.12. Windows and macOS
compatibility are configured for GitHub Actions but remain unverified until those hosted
jobs complete. Current supported Python metadata is 3.12 and newer.

## Windows: private Codex and optional Playwright MCP

1. Install Python 3.12+, [uv](https://docs.astral.sh/uv/getting-started/installation/), and
   (only for Playwright) Node.js 20+. Sign in to GitHub with access to the private BugAtlas
   repository and download `bugatlas-distributions-<commit>` from a successful Actions run.
   Extract the wheel to Downloads.
2. In PowerShell, install and check the wheel:

   ```powershell
   $wheel = "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
   uv tool install --from $wheel bugatlas
   bugatlas doctor
   bugatlas skills install --client codex --destination "$HOME\.agents\skills" --dry-run
   bugatlas skills install --client codex --destination "$HOME\.agents\skills"
   ```

3. Open `$HOME\.codex\config.toml` in a text editor and add the BugAtlas TOML entry above,
   preserving its existing content. Add the Playwright MCP JSON-equivalent TOML block below
   only if Node.js 20+ is installed:

   ```toml
   [mcp_servers.playwright]
   command = "npx"
   args = ["@playwright/mcp@latest"]
   ```

4. Restart Codex and verify BugAtlas tools are listed. Playwright downloads its browser on
   first use. Run `bugatlas doctor --format json` for local diagnostics. To remove the skills,
   run `bugatlas skills uninstall --client codex --destination "$HOME\.agents\skills"`.

The Playwright entry is independent. Removing it does not affect BugAtlas. BugAtlas does not
change Codex configuration automatically.

## Release preparation

The project builds wheel and sdist artifacts in CI, validates archive metadata and contents,
and performs isolated installs. The manual **Private release preparation** workflow checks
the requested version against `pyproject.toml` and the changelog, runs repository gates, and
stores private candidate archives as a short-lived Actions artifact. It does not create a
GitHub Release or publish packages. PyPI publication is not configured. Before a public
release, confirm the project name, select a stable semantic version, review the changelog and
license, configure a protected GitHub `pypi` environment and a PyPI Trusted Publisher, and
require a maintainer to approve each publishing run. Do not add a long-lived upload token.
The MCP Registry is a separate public directory and would require its own authorized
submission and metadata review. Skills remain distributed in the package and can be installed
into client discovery directories; no marketplace submission is prepared.

[MCP client documentation](MCP.md) · [Session storage contract](SESSIONS.md) ·
[Official uv tool guide](https://docs.astral.sh/uv/guides/tools/) ·
[Codex skills locations](https://developers.openai.com/api/reference/cli) ·
[Claude Code skills](https://code.claude.com/docs/en/skills) ·
[Cursor skills](https://cursor.com/docs/context/skills) ·
[Playwright MCP installation](https://playwright.dev/mcp/installation) ·
[PyPI Trusted Publishing](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/)
