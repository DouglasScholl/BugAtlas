# Install BugAtlas

BugAtlas needs Python 3.12 or newer. Its wheel contains the complete validated knowledge
catalog and six Agent Skills. Startup discovers them from the installed package, builds a
derived SQLite FTS5 index in the user cache when needed, and opens the persistent session
database in the user data directory. No repository checkout or Playwright installation is
needed for the core MCP server.

## Prerequisites

BugAtlas supports Python 3.12 or newer on Windows, Linux, and macOS. Use uv 0.13.9 or newer
for the commands below. Install Git when you need a source checkout. Use the official
[Python](https://www.python.org/downloads/), [uv](https://docs.astral.sh/uv/getting-started/installation/),
and [Git](https://git-scm.com/downloads) installers for your operating system.

On Windows PowerShell, uv can install a managed Python runtime; install Git with winget when
it is available:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
uv python install 3.12
winget install --id Git.Git -e
```

On Linux or macOS, install uv with its official installer and let it install Python:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
uv python install 3.12
```

Install Git with the operating system's package manager or the official installer. Open a
new terminal if `uv` or `git` is not found after installation.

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

On Linux or macOS, quote local artifact paths with double quotes in the same commands. To
install from the repository instead, clone the private checkout and run:

```sh
git clone https://github.com/DouglasScholl/BugAtlas.git
cd BugAtlas
uv sync --locked
uv run --locked bugatlas doctor
```

Other supported local artifact commands:

```powershell
python -m pip install "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
pipx install "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
uvx --from "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl" bugatlas doctor
```

For a source distribution, substitute `bugatlas-0.1.0.dev0.tar.gz`. These local artifact
forms do not require cloning the repository. The existing repository developer workflow
remains `uv sync --locked` followed by `uv run bugatlas ...`.

### Developer installation from a private checkout

For contributors or anyone who wants the catalog and skills in the checkout, install Git,
Python 3.12 or newer, and uv 0.13.9. Sign in to GitHub with access to the private repository;
use the normal credential manager and do not put a personal access token in the clone URL.

```sh
git clone https://github.com/DouglasScholl/BugAtlas.git
cd BugAtlas
uv sync --locked
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas doctor
```

`uv sync --locked` installs BugAtlas and the locked development tools into `.venv`. Windows
PowerShell uses the same commands, replacing `cd BugAtlas` with `Set-Location BugAtlas`.
The locked environment can also run the existing quality checks:

```sh
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy src
```

For Windows PowerShell, use those commands unchanged from the checkout root. The source
checkout is also the route for editing the YAML knowledge catalog and Agent Skills.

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

Codex uses `~/.agents/skills` as the user-level default on Windows, Linux, and macOS. The
installer prints the resolved destination and exact operations. Preview before installing:

```powershell
bugatlas skills list
bugatlas skills install --client codex --dry-run
bugatlas skills install --client codex
bugatlas skills uninstall --client codex --destination "$HOME\.agents\skills" --dry-run
bugatlas skills uninstall --client codex --destination "$HOME\.agents\skills"
```

For another client, pass its documented destination explicitly. Claude Code uses
`~/.claude/skills` for the user and `.claude/skills` for a project. Cursor supports
`~/.cursor/skills` and `~/.agents/skills` for the user and `.cursor/skills` or
`.agents/skills` in a project. A generic MCP client has no common skill directory, so it
requires `--destination`. Codex path conventions are documented in the
[OpenAI CLI guide](https://developers.openai.com/api/reference/cli); see the linked
[Claude Code](https://code.claude.com/docs/en/skills) and
[Cursor](https://cursor.com/docs/context/skills) guides for their current conventions.
Explicit `--destination` always overrides the Codex default. Start a new client session
after installation. Host discovery has not been exercised by the package smoke tests.

### Migrate legacy BugAtlas skills

If older BugAtlas skills already exist without an ownership manifest, first preview a
migration, then repeat without `--dry-run` to authorize it:

```powershell
bugatlas skills install --client codex --migrate-legacy --dry-run
bugatlas skills install --client codex --migrate-legacy
```

The installer recognizes a legacy copy only when its `SKILL.md` name matches and its
files also match known BugAtlas resource paths and content. It backs up each recognized
directory under `~/.agents/skills.bugatlas-backups/` before replacing it. On an installation
failure it restores the legacy directories automatically. Directories with unknown files,
symlinks, or uncertain ownership remain untouched; review and back them up or move them
yourself before trying again. Dry runs do not create the destination or backups.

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

The wheel is pure Python. Windows package CI previously exposed a Unicode console encoding
failure; the verified cause and fix status are in [Windows CI findings](WINDOWS_CI.md).
Current supported Python metadata is 3.12 and newer.

## Windows: private Codex and safe upgrades

1. Install Python 3.12+, [uv](https://docs.astral.sh/uv/getting-started/installation/), and
   (only for Playwright) Node.js 20+. Sign in to GitHub with access to the private BugAtlas
   repository and download `bugatlas-distributions-<commit>` from a successful Actions run.
   Extract the wheel to Downloads.
2. In PowerShell, install and check the wheel:

   ```powershell
   $wheel = "$HOME\Downloads\bugatlas-0.1.0.dev0-py3-none-any.whl"
   uv tool install --from $wheel bugatlas
   bugatlas doctor
   bugatlas skills install --client codex --dry-run
   bugatlas skills install --client codex
   ```

   To upgrade a tool installation with a newly downloaded private wheel, close Codex first,
   then run:

   ```powershell
   uv tool install --force --from $wheel bugatlas
   bugatlas skills install --client codex
   bugatlas doctor
   ```

3. Open `$HOME\.codex\config.toml` in a text editor and add the BugAtlas TOML entry above,
   preserving its existing content. Add the Playwright MCP JSON-equivalent TOML block below
   only if Node.js 20+ is installed:

   ```toml
   [mcp_servers.playwright]
   command = "npx"
   args = ["@playwright/mcp@latest"]
   ```

4. Restart Codex and verify BugAtlas tools are listed. Run `bugatlas doctor --format json`
   for local diagnostics. To remove the skills, run
   `bugatlas skills uninstall --client codex`.

Before upgrading a source-checkout MCP server on Windows, close Codex and wait for its
BugAtlas process to exit. If it remains, identify the exact process and command line:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -match 'bugatlas(\.exe)? mcp serve' } |
  Select-Object ProcessId, Name, CommandLine
```

Check that the process belongs to BugAtlas, then stop only that PID if necessary:

```powershell
Stop-Process -Id <PID>
```

From the repository checkout, update and validate:

```powershell
git pull --ff-only
uv sync --locked
uv run --locked bugatlas skills install --client codex --dry-run
uv run --locked bugatlas skills install --client codex
uv run --locked bugatlas doctor
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas skills validate
```

Restart Codex after validation and confirm its MCP tools are available. If `uv sync` reports
that Windows cannot replace `bugatlas.exe` or another file, close the host and stop only the
identified BugAtlas server process, then retry. BugAtlas does not terminate processes. A
lock reported by uv or another package manager is an external package-manager error; the CLI
can only explain locks encountered while it manages skills. Preserve the error output and
confirm it names the executable before taking action.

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

## Guided private installation for Linux and Windows

Use Python 3.12 or newer and the installer script, wheel and SHA-256 received
through your approved private distribution channel. Contributors can produce the
exact source-linked wheel and sdist with:

```sh
python scripts/build-private-distribution.py --revision HEAD --output private-dist
```

Run from a checkout with Git and uv. The builder archives the selected commit
and embeds the commit and package version. Existing manual `uv build` artifacts
remain usable with the manual setup. Use the source-linked wheel with the guided
installer. Verify the separate digest supplied with the approved artifact.

```sh
python install-bugatlas.py install --wheel <wheel> --sha256 <approved-sha256> --configure-codex
python install-bugatlas.py diagnose
```

On Windows PowerShell use `py -3.12` in place of `python` if needed. Replace angle
bracket placeholders with paths or hashes. Review the preview and confirm. Add
`--dry-run` to preview without writing. In unattended scripts `--yes` explicitly
authorizes the displayed plan. Use `--wheelhouse <approved-dependency-directory>`
to install runtime dependencies offline, or use your existing approved pip
configuration. The installer stores no package credentials.

The default managed installation is under `~/.bugatlas/installation`. Codex
Skills go under `~/.agents/skills`. The optional assisted step backs up the Codex
config and manages a single `mcp_servers.bugatlas` stanza. An existing manually
managed BugAtlas entry requires a manual migration. Review the backup before
making changes. Unrelated TOML and other Skills remain in place.

- `update` accepts a new approved wheel and digest. `repair` rebuilds from the
  installed artifact and repairs managed Skills and configuration.
- `diagnose` reports package identity, local CLI and storage checks, and a
  separate SDK STDIO probe under the calling process's environment. Restart
  Codex and verify live tool discovery and session persistence inside the client.
- `uninstall` removes the managed environment, Skill copies and own config
  section. Saved sessions and backups remain. An interrupted installer prints
  the failed stage and leaves the active configuration or its backup available.
  Use the same root and approved artifact when retrying repair.

The approved optional Codex configuration applies to user-level setup. For
other clients, follow the existing manual guides.
