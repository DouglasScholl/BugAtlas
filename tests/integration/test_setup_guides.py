"""The setup guides work as written: same Skills and server profile, real counts."""

import asyncio
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bugatlas.cli import main
from bugatlas.knowledge.catalog import load_catalog
from bugatlas.skills import PROFILES

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ("claude-code", "cursor", "generic-mcp")
TOOLS = {
    "get_catalog_info",
    "start_exploration",
    "explore_next",
    "record_outcomes",
    "finish_exploration",
}


def guide(name: str) -> str:
    return (ROOT / f"docs/agents/{name}.md").read_text(encoding="utf-8")


def install_command(name: str) -> list[str]:
    """The guide's own install command, without the `uv run --locked bugatlas` prefix."""
    lines = [
        line
        for line in guide(name).splitlines()
        if line.startswith("uv run --locked bugatlas skills install")
        and "/path/to/" in line
        and "--dry-run" not in line
    ]
    assert len(lines) == 1, lines
    return shlex.split(lines[0])[4:]


@pytest.mark.parametrize("name", GUIDES)
def test_guide_server_and_skills_are_the_same_pair(name, tmp_path, capsys):
    block = re.search(r"```json\n(\{.*?\n\})\n```", guide(name), re.DOTALL)
    assert block
    entry = json.loads(block.group(1))["mcpServers"]["bugatlas"]
    assert entry["command"] == "uv"
    args = entry["args"]
    start = args.index("bugatlas") + 1
    assert args[: start - 1] == [
        "--directory",
        "/absolute/path/to/BugAtlas",
        "run",
        "--locked",
    ]
    stores = [
        part
        for flag in ("index", "session-store", "offer-store", "telemetry-store")
        for part in (f"--{flag}", str(tmp_path / f"{flag}.db"))
    ]

    async def listed():
        server = StdioServerParameters(
            command=sys.executable,
            args=["-m", "bugatlas", *args[start:], *stores],
            cwd=str(ROOT),
        )
        async with (
            stdio_client(server) as (read, write),
            ClientSession(read, write) as client,
        ):
            await client.initialize()
            info = await client.call_tool("get_catalog_info", {})
            tools = {tool.name for tool in (await client.list_tools()).tools}
            return tools, json.dumps(info.structuredContent)

    tools, info = asyncio.run(listed())
    assert tools == TOOLS
    assert "routine-3" in info

    command = install_command(name)
    command[command.index("--destination") + 1] = str(tmp_path / "skills")
    assert main(command) == 0
    installed = {path.name for path in (tmp_path / "skills").iterdir() if path.is_dir()}
    assert installed == set(PROFILES["routine-3"])
    capsys.readouterr()


def test_copies_made_with_the_old_guide_are_pointed_to_the_same_profile(
    tmp_path, capsys
):
    copied = tmp_path / "skills"
    shutil.copytree(ROOT / "skills", copied)
    command = install_command("claude-code")
    command[command.index("--destination") + 1] = str(copied)
    assert main(command) != 0
    said = capsys.readouterr()
    assert "--profile routine-3" in said.err + said.out
    assert main([*command, "--migrate-legacy"]) == 0
    left = {path.name for path in copied.iterdir() if path.is_dir()}
    assert left == set(PROFILES["routine-3"])


def test_readme_counts_match_the_catalog():
    catalog = load_catalog(ROOT / "knowledge")
    counts = [
        len(catalog.patterns),
        len({pattern.category for pattern in catalog.patterns}),
        sum(item.status == "active" for item in catalog.heuristics),
        len(list((ROOT / "knowledge/rules").glob("*.yaml"))),
        sum(
            len(capability.rules)
            for domain in catalog.domains
            for capability in domain.capabilities
        ),
    ]
    english = (ROOT / "README.md").read_text(encoding="utf-8")
    portuguese = (ROOT / "README.pt-BR.md").read_text(encoding="utf-8")
    found = re.findall(
        r"(\d+) defect patterns across (\d+) categories, (\d+) reusable testing "
        r"heuristics, (\d+) combination rules and (\d+) domain rules",
        english,
    )
    found += re.findall(
        r"(\d+) padrões de defeitos em (\d+) categorias, (\d+) heurísticas de teste "
        r"reutilizáveis, (\d+) regras de combinação e (\d+) regras de domínio",
        portuguese,
    )
    assert len(found) == 3
    assert all([int(number) for number in row] == counts for row in found)
