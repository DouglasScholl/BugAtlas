"""Re-use S3's frozen inputs and recorder. Extra reads are measured separately."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "phase-s3"))
from measure import b, pair, run, total, wide


def compact():
    _, flat = pair(wide())
    rows = flat["plan"]
    labels = [row["target"] for row in rows[::10]]
    template = rows[:10]
    assert rows == [{**row, "target": label} for label in labels for row in template]
    return {**flat, "plan": template, "also_targets": labels[1:]}


async def evaluate(root):
    rankings = {2: [], 3: []}
    focused = []

    class Journey(b.Recorder):
        def __init__(self, client, version):
            super().__init__(client)
            self.version = version

        async def call(self, tool, args, label=""):
            large = tool == "start_exploration" and args == wide()
            if tool == "start_exploration" and self.version == 3:
                args = compact() if large else pair(args)[1]
            result = await super().call(tool, args, label)
            assert not self.calls[-1]["error"], result
            if tool == "explore_next" and "observations" in args:
                rankings[self.version].append(
                    [
                        {k: v for k, v in item.items() if k != "id"}
                        for item in result["candidates"]
                    ]
                )
            if large and self.version == 3:
                extra = b.Recorder(self.client)
                offset = 0
                while offset is not None:
                    view = await extra.call(
                        "explore_next",
                        {
                            "session_id": result["session_id"],
                            "focus": args["also_targets"][-1],
                            "scope_offset": offset,
                        },
                    )
                    assert (
                        view["scope_view"]["full_digest"]
                        == result["authorization"]["digest"]
                    )
                    offset = view["scope_view"].get("next")
                focused.extend(extra.calls)
            return result

    old = await run(root / "old", 2, Journey)
    new = await run(root / "new", 3, Journey)
    assert old == json.loads((HERE.parent / "phase-s3/routine-2.json").read_text())
    assert len(rankings[3]) == 32 and rankings[2] == rankings[3]
    assert all(
        r["ready"] and r["oracle"] and r["check"]
        for offers in rankings[3][-30:]
        for r in offers[:1]
    )
    return {
        **new,
        "identical_ordered_shortlists": len(rankings[3]),
        "focused": focused,
        "focused_variable_bytes": total(focused + new["stress"][-2:]),
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(asyncio.run(evaluate(Path(tmp))), indent=2))
