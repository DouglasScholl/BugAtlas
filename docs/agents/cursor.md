# Cursor

Cursor supports project MCP configuration in `.cursor/mcp.json` and project skills in `.cursor/skills/`. These paths and the MCP JSON shape were reviewed against current Cursor docs. The live Cursor connection and activation have not been tested here.

## Install skills

Copy complete directories from the BugAtlas checkout to the project:

```sh
mkdir -p /path/to/your-app/.cursor/skills
cp -R skills/* /path/to/your-app/.cursor/skills/
```

The current documented user skill directory can also be `~/.agents/skills/`. Keep the nested skill directory and its references/assets. Validate a destination that contains just the BugAtlas set with `uv run --locked bugatlas skills validate --root <skills-parent>`.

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
