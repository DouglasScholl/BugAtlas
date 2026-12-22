"""TASK-082 limit baseline on the synthetic Pilot 07A approximation.

For each historical ``explore_next`` step (#4, #6, #12, #13, #14, #17) and each
limit (omitted, 0, 1, 3, 5), the trail is replayed from scratch in a fresh
store up to that step, which is then sent with the limit replaced. Every cell
is an independent copy: no earlier variation leaks into a later one.

The cells are simulations of what the server would have offered; only the
historical limit at each step is the pilot's reconstruction. Usage::

    <tree>/.venv/bin/python evaluation/task082/limits.py --root <tree> --output out.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from evaluation.task082 import pilot07a

STEPS = ("4", "6", "12", "13", "14", "17")
LIMITS: tuple[int | None, ...] = (None, 0, 1, 3, 5)


def with_limit(step: pilot07a.Step, limit: int | None) -> pilot07a.Step:
    def args(state: pilot07a.State) -> dict[str, Any]:
        body = dict(step.args(state))
        body.pop("limit", None)
        if limit is not None:
            body["limit"] = limit
        return body

    return replace(step, args=args)


def cell(root: Path, n: str, limit: int | None) -> dict[str, Any]:
    trail = pilot07a.historical()
    index = next(i for i, s in enumerate(trail) if s.n == n)
    probe = {"ids": {}, "offers": [], "pending": {}, "session_id": "SES-" + "0" * 32}
    historical_limit = trail[index].args(probe).get("limit")
    steps = [*trail[:index], with_limit(trail[index], limit)]
    with tempfile.TemporaryDirectory(prefix="bugatlas-limits-") as data:
        log = asyncio.run(pilot07a.run_memory(root, Path(data), steps))
    row = log[-1]
    body = row["body"]
    offers = body.get("candidates") or []
    return {
        "step": n,
        "limit": "omitted" if limit is None else limit,
        "historical": limit == historical_limit,
        "ok": row["ok"],
        "offers": len(offers),
        "bytes": row["bytes"],
        "first": [
            {
                "title": item.get("title"),
                "oracle": item.get("oracle"),
                "basis": item.get("basis"),
            }
            for item in offers[:3]
        ],
        "deferred": body.get("deferred"),
        "context": bool(body.get("context")),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    rows = [cell(root, n, limit) for n in STEPS for limit in LIMITS]
    for row in rows:
        mark = "*" if row["historical"] else " "
        titles = "; ".join((f["title"] or "")[:40] for f in row["first"])
        print(
            f"#{row['step']:>3} {mark}{row['limit']!s:>7} offers={row['offers']} "
            f"{row['bytes']:>5}B {titles}"
        )
    if args.output:
        Path(args.output).write_text(
            json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
