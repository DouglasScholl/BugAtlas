"""Measure both arms separately using the R5 SDK accounting and isolated stores."""

import asyncio
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from statistics import median

from fixtures_s3 import cases, observation, outcome, pair, wide
from mcp.shared.memory import create_connected_server_and_client_session

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "phase-r5"))
import budgets as b

from bugatlas.mcp_server import create_server


def total(rows):
    return sum(r["request"] + r["delivered"] for r in rows)


class Arm(b.Recorder):
    def __init__(self, client, version):
        super().__init__(client)
        self.version = version

    async def call(self, tool, args, label=""):
        if tool == "start_exploration":
            args = pair(args)[self.version - 2]
        result = await super().call(tool, args, label)
        assert not self.calls[-1]["error"], result
        return result


async def run(data, version, recorder=Arm):
    app = create_server(b.config(data, "routine" if version == 2 else "routine-3"))
    async with create_connected_server_and_client_session(app) as client:
        tools = (await client.list_tools()).tools
        inputs = {
            t.name: b.size(t.inputSchema) + len(t.description.encode()) for t in tools
        }
        assert set(inputs) == set(b.ROUTINE_TOOLS) and len(tools) == 5
        rec = recorder(client, version)
        info = await rec.call("get_catalog_info", {})
        assert info["contract"] == f"routine-{version}"
        await b.representative_flow(rec)
        representative = rec.calls
        variable = [
            r
            for r in representative
            if r["tool"] in ("explore_next", "record_outcomes")
        ]
        stress = recorder(client, version)
        large = wide()
        opened = await stress.call("start_exploration", large)
        sid = opened["session_id"]
        offset = 0
        parts = []
        while offset is not None:
            page = await stress.call(
                "explore_next", {"session_id": sid, "scope_offset": offset}, "page"
            )
            parts.extend(page["scope_view"]["items"])
            offset = page["scope_view"].get("next")
        document = b.rebuild(parts)
        assert document.get("planning_contract") == (
            "routine-3" if version == 3 else None
        )
        assert len(document["scope"]["targets"]) == 8
        for target in document["scope"]["targets"]:
            if not target.get("discover_conditions"):
                target.pop("discover_conditions", None)
        canonical = json.dumps(
            document, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
        assert (
            hashlib.sha256(canonical.encode()).hexdigest()
            == opened["authorization"]["digest"]
        )
        obs = observation(large["scope"]["targets"][0]["label"])
        offered = await stress.call(
            "explore_next", {"session_id": sid, "observations": [obs]}
        )
        await stress.call(
            "record_outcomes",
            {"session_id": sid, "outcomes": [outcome(offered["candidates"][0]["id"])]},
        )
        rows = []
        for start, _ in cases():
            rec = recorder(client, version)
            await rec.call("get_catalog_info", {})
            opened = await rec.call("start_exploration", start)
            sid = opened["session_id"]
            obs = observation(start["scope"]["targets"][0]["label"])
            result = await rec.call(
                "explore_next", {"session_id": sid, "observations": [obs]}
            )
            candidate = result["candidates"][0]["id"]
            recorded = await rec.call(
                "record_outcomes", {"session_id": sid, "outcomes": [outcome(candidate)]}
            )
            assert recorded["recorded"][0]["evidence"] == "associated"
            rows.append(
                {
                    "start": rec.calls[1]["request"],
                    "offer": total(rec.calls[:3]),
                    "record": total(rec.calls),
                    "calls": len(rec.calls),
                }
            )
        return {
            "fixtures_sha256": hashlib.sha256(
                (HERE / "fixtures_s3.py").read_bytes()
            ).hexdigest(),
            "catalog": info["fingerprint"],
            "source_revision": info["source_revision"],
            "inputs": inputs,
            "total_inputs": sum(inputs.values()),
            "outputs": sum(b.size(t.outputSchema) for t in tools),
            "instructions": len(app.instructions.encode()),
            "representative": representative,
            "stress": stress.calls,
            "stress_variable_bytes": total(stress.calls[1:]),
            "variable_calls_per_investigation": len(variable) / 3,
            "variable_bytes_per_investigation": total(variable) / 3,
            "paired": rows,
            "median": {k: median(row[k] for row in rows) for k in rows[0]},
            "p95_record": sorted(row["record"] for row in rows)[28],
        }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(asyncio.run(run(Path(tmp), int(sys.argv[1]))), indent=2))
