"""Fixed text one version puts in front of an agent, in UTF-8 bytes.

    python evaluation/task083/cost.py --command VENV/bin/bugatlas --skills SKILLS_DIR

Bytes are bytes: real tokens come from the transcripts (``blind/analyze.py``).
A Skill is read only when its description matches, so the always-present part
(descriptions, tool schemas, server instructions) is reported apart.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def size(value: Any) -> int:
    text = (
        value
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    )
    return len(text.encode())


async def surface(command: str) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as data:
        flags = ["mcp", "serve", "--tool-profile", "routine-3"]
        for flag in ("index", "session-store", "offer-store", "telemetry-store"):
            flags += [f"--{flag}", f"{data}/{flag}.db"]
        server = StdioServerParameters(command=command, args=flags)
        async with stdio_client(server) as (r, w), ClientSession(r, w) as client:
            hello = await client.initialize()
            tools = (await client.list_tools()).tools
            return {
                "instructions": size(hello.instructions or ""),
                "tools": {
                    t.name: size(t.description or "") + size(t.inputSchema)
                    for t in tools
                },
                "tools_count": len(tools),
            }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--command", required=True)
    p.add_argument("--skills", type=Path, required=True)
    a = p.parse_args()
    found = asyncio.run(surface(a.command))
    found["skills"] = {}
    for name in ("qa-exploration", "bugatlas-routine"):
        text = (a.skills / name / "SKILL.md").read_text(encoding="utf-8")
        head = re.search(
            r"^description:(.*?)^(?:\w|---)", text, re.MULTILINE | re.DOTALL
        )
        found["skills"][name] = {
            "description": size(head.group(1).strip()) if head else None,
            "body": size(text),
        }
    found["always_present"] = (
        found["instructions"]
        + sum(found["tools"].values())
        + sum(item["description"] or 0 for item in found["skills"].values())
    )
    print(json.dumps(found, indent=2))


if __name__ == "__main__":
    main()
