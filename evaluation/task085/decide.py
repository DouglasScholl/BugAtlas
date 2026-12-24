"""One line per run, then the decision rule fixed in PROTOCOL.md. Costs nothing.

python -m evaluation.task085.decide --work DIR --stage triage
python -m evaluation.task085.decide --work DIR --stage confirm --arm K
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from typing import Any

ALPHA = 0.10
MIN_GAIN = 1.0
SHUFFLES = 20_000


def tools_seen(stream: Path) -> tuple[list[str], int, list[str]]:
    """Tools listed at the start, and how often BugAtlas and Skills were really used."""
    listed: list[str] = []
    atlas = 0
    skills: list[str] = []
    for line in stream.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            listed = [str(name) for name in event.get("tools", [])]
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for item in content if isinstance(content, list) else ():
            if item.get("type") != "tool_use":
                continue
            value = item.get("input") or {}
            atlas += str(item["name"]).startswith("mcp__bugatlas__")
            if item["name"] == "Skill":
                skills.append(str(value.get("skill") or value.get("command")))
            elif "/skills/" in str(value.get("file_path", "")):
                skills.append(str(value["file_path"]).split("/skills/")[-1])
    return listed, atlas, skills


def rows(work: Path) -> list[dict[str, Any]]:
    scores: dict[str, Any] = {}
    for path in work.glob("scores-*.json"):
        document = json.loads(path.read_text(encoding="utf-8"))
        for name, score in document["runs"].items():
            scores[name] = {**score, "planted": document["defects"]}
    result = []
    for path in sorted(work.glob("runs/*/meta.json")):
        meta = json.loads(path.read_text())
        listed, atlas, skills = tools_seen(path.parent / "stream.jsonl")
        available = any("bugatlas" in tool for tool in listed)
        if not meta["aborted"] and available != (meta["arm"] == "I"):
            raise ValueError(
                f"{meta['run']}: BugAtlas was {'' if available else 'not '}available; "
                "the comparison is void."
            )
        log = path.parent / "browser.jsonl"
        browser = log.read_text().splitlines() if log.exists() else []
        score = scores.get(meta["run"], {})
        result.append(
            {
                **meta,
                "found": score.get("found"),
                "planted": score.get("planted"),
                "disputed": score.get("disputed"),
                "false_reports": score.get("false_reports"),
                "browser_calls": len(browser),
                "atlas_calls": atlas,
                "skills": skills,
            }
        )
    return result


def usable(table: list[dict[str, Any]]) -> dict[str, dict[str, list[int]]]:
    """Defects found, by lab and arm. Aborted runs are listed, never averaged."""
    grouped: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for row in table:
        if row["aborted"]:
            continue
        if row["found"] is None:
            raise ValueError(f"{row['run']} has no score yet.")
        grouped[row["lab"]][row["arm"]].append(len(row["found"]))
    return grouped


def lab_problem(found: list[int], planted: int) -> tuple[bool, str] | None:
    """Whether to discard a lab, and why. One that P solves, or cannot touch,
    separates nothing."""
    share = fmean(found) / planted
    if share == 0 or share > 0.8:
        return True, f"P found {share:.0%}: discarded."
    if not 0.2 <= share <= 0.6:
        note = f"P found {share:.0%}, outside 20-60%: little room to see a difference."
        return False, note
    return None


def keep_labs(
    grouped: dict[str, dict[str, list[int]]], planted: dict[str, int], needed: int
) -> dict[str, dict[str, list[int]]]:
    """Only labs that can decide something, or an error when too few are left."""
    kept = {}
    for lab, arms in grouped.items():
        discard, note = lab_problem(arms["P"], planted[lab]) or (False, "")
        if note:
            print(f"lab {lab}: {note}")
        if not discard:
            kept[lab] = arms
    if len(kept) < needed:
        raise ValueError(f"{len(kept)} usable labs; this stage needs {needed}.")
    return kept


def permutation(
    grouped: dict[str, dict[str, list[int]]], arm: str, base: str, seed: int = 85
) -> tuple[float, float]:
    """Mean gain across labs and its one-sided p, shuffling only within each lab."""
    pairs = [(lab[arm], lab[base]) for lab in grouped.values()]
    if not pairs or any(not a or not b for a, b in pairs):
        raise ValueError(f"Every lab needs runs of {arm} and {base}.")
    gain = fmean(fmean(a) - fmean(b) for a, b in pairs)
    draw = random.Random(seed)
    as_large = 0
    for _ in range(SHUFFLES):
        gains = []
        for a, b in pairs:
            pool = [*a, *b]
            draw.shuffle(pool)
            gains.append(fmean(pool[: len(a)]) - fmean(pool[len(a) :]))
        as_large += fmean(gains) >= gain - 1e-9
    return gain, (as_large + 1) / (SHUFFLES + 1)


def triage(grouped: dict[str, dict[str, list[int]]]) -> str:
    means = {arm: fmean(fmean(lab[arm]) for lab in grouped.values()) for arm in "PIKX"}
    shown = ", ".join(f"{arm} {value:.2f}" for arm, value in means.items())
    lines = [f"means: {shown}"]
    if means["I"] <= means["P"] - MIN_GAIN:
        lines.append("I is below P by 1 or more: turn offers off by default now.")
    best = max("IK", key=lambda arm: means[arm])
    lines.append(
        f"confirm {best} against P" + (" and X" if best == "K" else "")
        if means[best] > means["P"]
        else "no arm passes: the product is record, memory and authorization."
    )
    return "\n".join(lines)


def confirm(grouped: dict[str, dict[str, list[int]]], arm: str) -> str:
    lines = []
    passed = {}
    for base in ("P", "X") if arm == "K" else ("P",):
        gain, p = permutation(grouped, arm, base)
        passed[base] = gain >= MIN_GAIN and p < ALPHA
        lines.append(f"{arm} - {base}: {gain:+.2f} defects, p={p:.3f}")
    if not passed["P"]:
        lines.append(f"{arm} is not confirmed.")
    elif arm == "K" and not passed["X"]:
        lines.append("The gain is the question's, not the catalog's.")
    else:
        lines.append(f"{arm} is confirmed.")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--stage", choices=("triage", "confirm"), required=True)
    p.add_argument("--arm", choices=("I", "K"))
    a = p.parse_args()
    if a.stage == "confirm" and not a.arm:
        p.error("--stage confirm needs --arm, the one the triage chose")
    table = rows(a.work)
    for row in table:
        print(json.dumps(row, ensure_ascii=False))
    grouped = usable(table)
    planted = {row["lab"]: row["planted"] for row in table if row["planted"]}
    grouped = keep_labs(grouped, planted, 1 if a.stage == "triage" else 2)
    print(triage(grouped) if a.stage == "triage" else confirm(grouped, a.arm))


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        sys.exit(f"Stopped: {error}")
