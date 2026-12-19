# Cursor

Cursor supports project MCP configuration in `.cursor/mcp.json` and project skills in `.cursor/skills/`. These paths and the MCP JSON shape were reviewed against current Cursor docs. The live Cursor connection and activation have not been tested here.

## Install skills

Copy complete directories from the BugAtlas checkout to the project:

```sh
mkdir -p /path/to/your-app/.cursor/skills
cp -R skills/* /path/to/your-app/.cursor/skills/
```

The current documented user skill directory can also be `~/.agents/skills/` or `~/.cursor/skills/`. Keep the nested skill directory and its references/assets. Validate a destination that contains just the BugAtlas set with `uv run --locked bugatlas skills validate --root <skills-parent>`.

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

Keep the existing `~/.cursor/mcp.json` entries. To run the `routine-3` contract, change only the BugAtlas `args` of the entry shown in [Register MCP servers](#register-mcp-servers):

```json
"args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio", "--tool-profile", "routine-3", "--area-survey"]
```

Restart Cursor after the Skills and server files change. Confirm `get_catalog_info` reports the loaded catalog fingerprint and that `survey_areas` is listed.

To reverse the update, check out the previous revision, run `uv sync --locked`, reinstall the `routine-3` Skills with the same install command, and restart Cursor. Do not delete unrelated MCP servers or edited Skill files.

## Register MCP servers

Create or merge `.cursor/mcp.json` in the project. Change the checkout path to the absolute BugAtlas source path.

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio"]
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

Open Cursor MCP settings and confirm both servers are enabled and the tools appear. Start a new agent request to activate `exploratory-testing` for a specific in-scope module. Ask it to use the session checkpoint and report tools to resume. For a full tool sequence and user/agent responsibilities, see [Getting Started](../getting-started.md).

## Troubleshooting

- Check valid JSON and the project root Cursor actually opened.
- Confirm `uv` and `npx` are on the PATH visible to Cursor. Restart Cursor after changing PATH.
- Run the BugAtlas command in a terminal from the configured checkout to view startup diagnostics.
- Correct the checkout path if the server says the `knowledge` directory is missing.
- Confirm skill files are under `.cursor/skills/<skill-name>/SKILL.md`, not one directory level deeper.
