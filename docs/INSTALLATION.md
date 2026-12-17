# Install BugAtlas

BugAtlas ships with its own runtime. You do not need Python, Git or uv, and you never edit
configuration files by hand. The installer sets up the `bugatlas` command and the six
BugAtlas Agent Skills. If Codex is installed, it also adds the BugAtlas MCP server to Codex.
Your existing settings, other MCP servers and other Skills are kept.

**Supported:** Windows 10/11 (x64) and Linux x86_64 with glibc (Ubuntu, Debian, Fedora and
similar). BugAtlas is private. Download it only from the private release page of
`DouglasScholl/BugAtlas`, while you are signed in to GitHub with access to the repository.
For macOS and manual setups, see [advanced installation](ADVANCED_INSTALLATION.md).

## Windows installation

1. On the release page, download **`BugAtlas-Setup.exe`**.
2. Run it. The installer is not code-signed, so Windows may show *"Windows protected your
   PC"*. Choose **More info → Run anyway** only if you downloaded it from the private
   release.
3. Click **Next** and **Install**. A console window lists what will change. Type `y` and
   press Enter to confirm.
4. Quit Codex completely (also from the system tray) and open it again.

No administrator rights are needed. BugAtlas installs into
`%LOCALAPPDATA%\Programs\BugAtlas`, and the `bugatlas` command works in new terminals.

## Linux installation

1. On the release page, download **`bugatlas-install.sh`** and
   **`bugatlas-<version>-linux-x86_64.tar.gz`** into the same folder.
2. In that folder, run:

   ```sh
   sh bugatlas-install.sh
   ```

3. Review the plan, type `y` and press Enter.
4. Restart Codex.

If you are already signed in to the GitHub CLI (`gh auth login`), you can download only the
script. It fetches the bundle itself. Before installing, the script checks the bundle's
SHA-256 against the value recorded for that release. Do not run it with `sudo`; BugAtlas
installs for your user only, in `~/.local/lib/bugatlas` and `~/.local/bin/bugatlas`.

## What the installer changes

| Item | Location | Notes |
| --- | --- | --- |
| Program | Windows `%LOCALAPPDATA%\Programs\BugAtlas`; Linux `~/.local/lib/bugatlas` | The current and the previous version are kept |
| Command | `bugatlas` (Windows user PATH; Linux `~/.local/bin`) | |
| Agent Skills | `~/.agents/skills` (six folders) | Other Skills are not touched |
| Codex | Only the `[mcp_servers.bugatlas]` entry in `~/.codex/config.toml` | A backup is saved first, under `backups` in the program folder |
| Sessions | Not changed | Kept through updates, rollback and uninstall |

The plan always shows the exact paths. Nothing changes until you confirm. Use `--codex no`
to skip the Codex step.

## Updating

```sh
bugatlas update
```

The command shows the installed and the available version and asks for confirmation. It
then downloads the update and checks its SHA-256 and source revision. The new version is
tested with temporary storage before it replaces the current one. Restart Codex afterwards.
The update needs the GitHub CLI with a login (`gh auth login`). Without it, or on an
offline computer:

- **Windows:** download and run the new `BugAtlas-Setup.exe`. It updates in place.
- **Linux:** download the new `bugatlas-install.sh` and bundle, then run the script again.
- **Either platform:** download the bundle and `bugatlas-release.json` into the same folder,
  then run `bugatlas update --from <bundle file>`.

Use `bugatlas update --check` to see whether an update is available. To return to the
version you had before the last update, run `bugatlas update --rollback`. Rollback is
refused if your session database was already upgraded beyond what the older version can
read, so no sessions are lost.

## Choosing the server profile and Skills

Legacy stays the default with 26 tools. The five-tool profiles share
`qa-exploration` and `bugatlas-routine`. The adapter requires the selected
profile and contract to match the live catalog. Choose `routine` for
`routine-2` or explicitly select experimental `routine-3` for `routine-3`.
The latter requires the S4 server with `also_targets`. Stop on a mismatch.

```text
bugatlas install --bundle <file> --tool-profile routine   # new install, routine pair
bugatlas install --bundle <file> --tool-profile routine-3 # experimental new install
bugatlas profile show
bugatlas profile set routine-3                            # opt in on an existing install
bugatlas profile set routine                              # switch an existing installation
bugatlas profile set legacy                               # rollback
```

A switch changes the Codex server arguments (`--tool-profile routine`), the Skills and the
installation record together, then verifies that the server publishes the profile's tools, the
Skills match and the Codex entry agrees. Any failure restores all three. Retired Skills are copied to
`<skills>.bugatlas-backups/`; edited, extended, symlinked or unrelated Skill directories are kept.
Both routine profiles require a managed Codex entry. Restart the host after
each switch. Other clients need matching server arguments. A locally edited
adapter can prevent verified v3 activation. Keep edits and reconcile them
before retrying. Managed v3 switches refuse custom session, offer or profile
environment overrides and explicit store arguments. Spell out profile flags.
Choose the profile explicitly if the existing entry already enables a routine server. For manual setups follow
the [separate path procedure](ROUTINE_MCP_CONTRACT.md#start-with-routine-3-opt-in).

The area survey and coverage memory are separate opt-ins on a `routine-3` server
(`--area-survey`, `--coverage-memory PATH`, or `BUGATLAS_AREA_SURVEY=1` and
`BUGATLAS_COVERAGE_MEMORY`). The installer does not enable them; add the arguments to the
server entry only with the operator's consent. Removing them is the rollback; the memory file
can be deleted at any time.

Before downgrading, finish or export v3 work with its matching CLI. Switch
back to the original profile, restart and verify the catalog before resuming.
Keep both v3 files for future use. The installer never converts sessions.
Select a supported profile before rolling back a v3 installation to an older
binary. Earlier routine-2 installations retain the legacy rollback behavior
when a release predates profiles.

## Repairing and checking

```sh
bugatlas doctor
bugatlas repair
```

`doctor` reports the package and source revision, Agent Skills, the Codex entry, storage
permissions and an MCP STDIO start of the configured server. It cannot see inside Codex.
To confirm discovery, open Codex and check that the BugAtlas tools are listed. `repair`
finishes interrupted runs, restores missing Skills, the command and the Codex entry (it asks
first), and removes old versions that are no longer in use. It lists anything that needs
you, for example an entry you edited by hand.

A Skills installation dry run reports `current` only when the managed files match
the bundle and manifest. `update` restores missing managed files and keeps local
edits. `preserve` means files are complete but locally edited. Unrelated files
remain outside BugAtlas ownership. Resolve symlinks before repairing managed paths.

## Uninstalling

- **Windows:** *Settings → Apps → Installed apps → BugAtlas → Uninstall*, or run
  `bugatlas uninstall`.
- **Linux:** `bugatlas uninstall`.

This removes the program, the `bugatlas` command, the BugAtlas Skills (your edited files
stay) and the BugAtlas Codex entry. Your session history and the configuration backups are
kept. Running it again is harmless.

## Moving from an older installation

Run the installer as described above. It detects the following and migrates them:

- **uv tool installation** (`uv tool install …`): the installer migrates it, then removes it
  once the new version is verified. Use `--keep-previous` to keep it.
- **Source checkout** used by Codex (`uv --directory … run bugatlas mcp serve`): the entry
  is migrated and the checkout is not touched.
- **Phase 09.7 guided installation** (`~/.bugatlas/installation`): the installer takes over
  its Codex entry and Skills and removes its package. Its backups are kept.
- **Hand-written Codex entry** for BugAtlas: the installer replaces it with the managed
  entry. Explicit `env` values (such as `BUGATLAS_SESSION_STORE`), extra server flags and
  settings such as `startup_timeout_sec` are kept.
- **Older BugAtlas Skills without ownership records**: they are backed up to
  `~/.agents/skills.bugatlas-backups/` and replaced.

The installer stops without changing anything when ownership is unclear, for example when
`[mcp_servers.bugatlas]` runs a different program or is written as an inline table. In
that case, rename or fix the entry, or run with `--codex no`. Entries for BugAtlas in
Claude Code or Cursor are reported but not edited. Point them at `bugatlas mcp serve`.

## Troubleshooting

| Message | What to do |
| --- | --- |
| *Integrity check failed* | Download the file again from the release page. Nothing was changed. |
| *GitHub CLI … not installed / not signed in* | Install [GitHub CLI](https://cli.github.com) and run `gh auth login`, or use the offline update above. |
| *Another BugAtlas installer is running* | Wait for it to finish. A crashed run is detected and cleaned up automatically. |
| *Older version … is still in use* | Close Codex. The old copy is removed by the next update or `bugatlas repair`. |
| *cannot tell whether that entry belongs to it* | Your Codex config has a different `bugatlas` server. Rename it or use `--codex no`. |
| *missing prerequisite 'tar'* (Linux) | Install it with your package manager. |
| *no permission to write* | Run as your normal user, not as administrator or with `sudo`. |
| Codex does not show BugAtlas tools | Quit Codex completely and reopen it, then run `bugatlas doctor`. |
| `bugatlas` not found right after installing | Open a new terminal (Linux: log in again if `~/.local/bin` was just created). |

Every installer run is logged to `logs/lifecycle.log` in the program folder. For catalog,
MCP and Skill problems, see [troubleshooting](troubleshooting.md). After installation,
continue with [Getting Started](getting-started.md).
