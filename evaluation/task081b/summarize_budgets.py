"""Summarize offer and response sizes from TASK-081B results and captures.

    uv run --locked python evaluation/task081b/summarize_budgets.py

Reads evaluation/task081b/results/final-*.json (in-process, compact UTF-8
JSON) and the stdio captures, and writes budgets-offers.json. Limits are the
R2 section 7 figures in docs/CONTEXT_BUDGETS.md.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMITS = {"candidate": 450, "shortlist": 2500, "detail": 3500, "record": 700}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    out: dict = {"limits": LIMITS, "by_limit": {}, "captures": {}}
    for limit in (0, 1, 3, 5):
        rows = []
        for name in ("dev", "c080b", "c080b_pairs"):
            path = (
                HERE
                / "results"
                / (
                    f"final-{name}.json"
                    if limit == 3
                    else f"final-{name}-l{limit}.json"
                )
            )
            rows += load(path)["rows"]
        offers = [offer for row in rows for offer in row["offers"]]
        portuguese = [
            o["bytes"] for row in rows if row["lang"] == "pt" for o in row["offers"]
        ]
        out["by_limit"][str(limit)] = {
            "contexts": len(rows),
            "offers": len(offers),
            "max_response": max((r["response_bytes"] or 0) for r in rows),
            "max_offer": max((o["bytes"] for o in offers), default=0),
            "max_portuguese_offer": max(portuguese, default=0),
            "max_detail": max(
                (b for r in rows for b in r.get("detail_bytes", [])), default=0
            ),
        }
    for capture in sorted(HERE.glob("routine3-capture*.json")):
        data = load(capture)
        sizes: dict[str, int] = {}
        for context in data["contexts"]:
            for call in context["calls"]:
                for offer in call["response"].get("candidates", []) or []:
                    kind = (
                        "offer(ready)" if offer.get("ready") else "offer(conditional)"
                    )
                    if context.get("lang") == "pt":
                        kind += "(pt)"
                    raw = json.dumps(offer, separators=(",", ":"), ensure_ascii=False)
                    sizes[kind] = max(sizes.get(kind, 0), len(raw.encode()))
                key = call["tool"] + (
                    "(detail)" if "detail" in call["arguments"] else ""
                )
                sizes[key] = max(sizes.get(key, 0), call["response_bytes"])
        out["captures"][capture.name] = sizes
    (HERE / "budgets-offers.json").write_text(
        json.dumps(out, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
