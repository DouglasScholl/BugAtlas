"""R5 context measurements, kept independent: schemas, Skill content, responses.

Usage: uv run python evaluation/phase-r5/measure_r5.py OUTPUT.json

All numbers are UTF-8 bytes of compact JSON or file content. Tokens are not
observed by this script and none are reported. Responses come from the documented
flow in skills/bugatlas-routine/references/routine-contract.md run against a real
in-process MCP server (fictional data, temporary stores).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import tempfile
from pathlib import Path

from mcp.shared.memory import create_connected_server_and_client_session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "integration"))
import test_routine_skill_contracts as flow

from bugatlas.mcp_server import create_server

CEILINGS = {"qa-exploration/SKILL.md": 6000, "bugatlas-routine/SKILL.md": 3000}


def size(value: object) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


def skill_content() -> dict[str, object]:
    out: dict[str, object] = {}
    for name in ("qa-exploration", "bugatlas-routine"):
        files = {
            p.relative_to(ROOT / "skills" / name).as_posix(): len(p.read_bytes())
            for p in sorted((ROOT / "skills" / name).rglob("*"))
            if p.is_file()
        }
        out[name] = {
            "files": files,
            "skill_md": files["SKILL.md"],
            "references": sum(v for k, v in files.items() if k != "SKILL.md"),
        }
    out["always_loaded"] = sum(
        out[n]["skill_md"]
        for n in ("qa-exploration", "bugatlas-routine")  # type: ignore[index]
    )
    out["ceilings"] = CEILINGS
    return out


async def run() -> dict[str, object]:
    d = Path(tempfile.mkdtemp())
    examples = flow._examples()
    first = {n: p for n, p in reversed(examples)}
    explore = [p for n, p in examples if n == "explore_next"]
    record = next(p for n, p in examples if n == "record_outcomes")
    zero = "SES-" + "0" * 32
    responses: list[dict[str, object]] = []
    async with create_connected_server_and_client_session(
        create_server(flow._config(d))
    ) as client:
        tools = (await client.list_tools()).tools
        schemas = {
            "tools": len(tools),
            # R5 accounting: compact JSON of {name, description, inputSchema}.
            "r5_name_description_input_json": sum(
                size(
                    {
                        "name": t.name,
                        "description": t.description or "",
                        "inputSchema": t.inputSchema,
                    }
                )
                for t in tools
            ),
            # R3/R4 accounting: compact JSON of each inputSchema plus raw UTF-8 description.
            "r3_comparable_input_plus_descriptions": sum(
                size(t.inputSchema) + len((t.description or "").encode("utf-8"))
                for t in tools
            ),
            "output_schemas": sum(size(t.outputSchema or {}) for t in tools),
            "listing_sha256": hashlib.sha256(
                json.dumps(
                    [t.model_dump(mode="json", exclude_none=True) for t in tools],
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest(),
        }

        async def call(name: str, args: dict) -> dict:
            result = await client.call_tool(name, args)
            assert not result.isError
            body = size([c.model_dump(mode="json") for c in result.content])
            responses.append(
                {"tool": name, "request_bytes": size(args), "response_bytes": body}
            )
            return result.structuredContent  # type: ignore[return-value]

        await call("get_catalog_info", {})
        sid = (await call("start_exploration", first["start_exploration"]))[
            "session_id"
        ]
        swap = flow._swap
        ex = await call("explore_next", swap(explore[0], {zero: sid}))
        cid = ex["candidates"][0]["id"]
        await call(
            "explore_next", swap(explore[1], {zero: sid, "HYP-" + "0" * 24: cid})
        )
        await call(
            "record_outcomes",
            swap(
                record,
                {
                    zero: sid,
                    "HYP-" + "0" * 24: cid,
                    "OBS-" + "0" * 24: next(iter(ex["saved"]["ids"].values())),
                },
            ),
        )
        await call("finish_exploration", swap(first["finish_exploration"], {zero: sid}))
    return {
        "schemas": schemas,
        "skills": skill_content(),
        "responses": {
            "calls": responses,
            "total_response_bytes": sum(r["response_bytes"] for r in responses),  # type: ignore[misc]
            "largest_response_bytes": max(r["response_bytes"] for r in responses),  # type: ignore[type-var]
        },
        "tokens": "not observed",
    }


if __name__ == "__main__":
    data = asyncio.run(run())
    Path(sys.argv[1]).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(data["schemas"]), json.dumps(data["skills"]["always_loaded"]))  # type: ignore[index]
