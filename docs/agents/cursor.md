# Cursor

Cursor supports project MCP configuration in `.cursor/mcp.json` and project skills in `.cursor/skills/`. These paths and the MCP JSON shape were reviewed against current Cursor docs. The live Cursor connection and activation have not been tested here.

## Install skills

Run this from the BugAtlas checkout. It installs `qa-exploration` and `bugatlas-routine`, the two Skills that match the server entry below:

```sh
uv run --locked bugatlas skills install --client cursor --profile routine-3 --destination /path/to/your-app/.cursor/skills --dry-run
uv run --locked bugatlas skills install --client cursor --profile routine-3 --destination /path/to/your-app/.cursor/skills
```

The Skills and the server must be the same pair: `routine-3` Skills with a `--tool-profile routine-3` server. Without that option the server starts the older `legacy` contract and these Skills stop at the mismatch.

If you copied the whole `skills/` folder before, as this guide used to say, the command stops without changing anything. Repeat it with `--migrate-legacy --dry-run`, review the plan, then run it without `--dry-run`: the old copies are backed up next to the destination.

The user skill directory can also be `~/.agents/skills/` or `~/.cursor/skills/`. Use one location only.

## Update a Linux checkout used by Cursor

These commands match the supported checkout workflow. They keep other MCP servers and edited Skills.

```sh
cd /path/to/BugAtlas
git pull --ff-only
uv sync --locked
uv run --locked bugatlas skills install --client cursor --profile routine-3 --destination ~/.cursor/skills --dry-run
uv run --locked bugatlas skills install --client cursor --profile routine-3 --destination ~/.cursor/skills
uv run --locked bugatlas knowledge validate
uv run --locked bugatlas skills validate --skill ~/.cursor/skills/qa-exploration
uv run --locked bugatlas skills validate --skill ~/.cursor/skills/bugatlas-routine
```

Keep the existing `~/.cursor/mcp.json` entries. If the BugAtlas entry has no `--tool-profile`, change only its `args` to those shown in [Register MCP servers](#register-mcp-servers). To add the optional area survey, which lists `survey_areas` as a sixth tool, use:

```json
"args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio", "--tool-profile", "routine-3", "--area-survey"]
```

Restart Cursor after the Skills and server files change. Confirm `get_catalog_info` reports the loaded catalog fingerprint.

To reverse the update, check out the previous revision, run `uv sync --locked`, reinstall the `routine-3` Skills with the same install command, and restart Cursor. Do not delete unrelated MCP servers or edited Skill files.

## Register MCP servers

Create or merge `.cursor/mcp.json` in the project. Change the checkout path to the absolute BugAtlas source path.

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio", "--tool-profile", "routine-3"]
    },
    "playwright": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@playwright/mcp", "--isolated"]
    }
  }
}
```

Node.js 20+ is needed for Playwright MCP. Leave it out when browser access is not authorized or required.

## Verify and use

Open Cursor MCP settings and confirm both servers are enabled. Check that the BugAtlas server lists five tools: `get_catalog_info`, `start_exploration`, `explore_next`, `record_outcomes` and `finish_exploration`. A list of about 26 tools means the `--tool-profile` option is missing.

Start a new agent request to explore a specific in-scope module with `qa-exploration` and `bugatlas-routine`. To resume, provide the session ID. For the tool sequence, see [the routine contract](../ROUTINE_MCP_CONTRACT.md).

## Troubleshooting

- Check valid JSON and the project root Cursor actually opened.
- Confirm `uv` and `npx` are on the PATH visible to Cursor. Restart Cursor after changing PATH.
- Run the BugAtlas command in a terminal from the configured checkout to view startup diagnostics.
- Correct the checkout path if the server says the `knowledge` directory is missing.
- Confirm skill files are under `.cursor/skills/<skill-name>/SKILL.md`, not one directory level deeper.
