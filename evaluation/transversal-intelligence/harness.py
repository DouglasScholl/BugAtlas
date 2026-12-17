"""Journey harness for transversal intelligence (TASK-072), MCP STDIO, fictional data.

    python evaluation/transversal-intelligence/harness.py --checkout . --set dev --out after-dev.json

``--checkout`` is any worktree (the base commit gives the "before" numbers). A scripted
agent calls ``start_exploration`` once, then ``explore_next`` with each step's
observations (plain scenario text, no domain or capability labels), and reads
candidate detail only to check read-only wording (those reads are *optional* calls and
are counted apart). Nothing is observed in a real application: the numbers describe
planner behaviour on fixtures. Definitions are fixed in the README before any run.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from mcp import ClientSession
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "base_harness", HERE.parent / "exploratory-intelligence" / "harness.py"
)
assert spec and spec.loader
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

GENERIC = re.compile(r"paging|skip or repeat|sorting and paging", re.IGNORECASE)


class Counting(base.Agent):  # type: ignore[misc]
    def __init__(self, client: ClientSession, tools: dict[str, Any]) -> None:
        super().__init__(client, tools)
        self.bytes_in = 0
        self.optional = 0

    async def call(
        self, tool: str, args: dict[str, Any], *, counted: bool = True
    ) -> tuple[bool, dict[str, Any]]:
        sent = self.offered(tool, args)
        if counted:
            self.bytes_in += base.size(sent)
        else:
            self.optional += 1
        return await super().call(tool, args, counted=counted)  # type: ignore[no-any-return]


def observations(items: list[dict[str, Any]], target_default: str) -> list[Any]:
    rows: list[Any] = []
    for item in items:
        row = {k: v for k, v in item.items() if v is not None}
        row.setdefault("target", target_default)
        row.setdefault("component", "data_table")
        row.setdefault("operation", "read")
        rows.append(row)
    return rows


def domain_ids(context: dict[str, Any] | None, notes: list[str]) -> set[str]:
    found: set[str] = set()
    for label in (context or {}).get("domains", []):
        if "(composed" not in label:
            found.add(label.split(" ")[0])
    for note in notes:
        for word in re.findall(r"[a-z_]+", note):
            found.add(word)
    return found


async def journey(agent: Counting, scenario: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"id": scenario["id"], "kind": scenario["kind"]}
    ok, started = await agent.call("start_exploration", scenario["start"])
    if not ok:
        out["start_error"] = started.get("error") or started
        return out
    sid = started["session_id"]
    labels = {v: k for k, v in started["targets"].items()}
    notes = started.get("notes", [])
    expected = set(scenario["domains_expected"])
    seen_domains: set[str] = domain_ids(None, notes)
    out["start_bytes"] = base.size(started)
    first_class: int | None = 1 if expected & seen_domains else None
    first_useful: int | None = None
    ready_useful: int | None = None
    obs_sent = 0
    obs_at_class: int | None = 0 if first_class else None
    shown: list[dict[str, Any]] = []
    titles_seen: list[str] = []
    redundant = inapplicable = executable = 0
    fp_ready_negative = 0
    context_bytes = 0
    useful_re = re.compile(scenario["useful"], re.IGNORECASE)
    default_target = scenario["start"]["plan"][0]["target"]
    for step in scenario["steps"]:
        rows = observations(step["observe"], default_target)
        obs_sent += len(rows)
        args = {"session_id": sid, "limit": 5, "observations": rows}
        ok, response = await agent.call("explore_next", args)
        if not ok:
            out.setdefault("rejections", []).append(response.get("error"))
            continue
        context = response.get("context")
        if context:
            context_bytes += base.size(context)
        seen_domains |= domain_ids(context, [])
        if first_class is None and expected & seen_domains:
            first_class, obs_at_class = agent.calls, obs_sent
        candidates = await base.read(agent, sid, labels, response.get("candidates", []))
        titles = [re.sub(r"\W+", " ", c["title"]).strip().lower() for c in candidates]
        redundant += (
            len(titles) - len(set(titles)) + sum(t in titles_seen for t in set(titles))
        )
        titles_seen.extend(titles)
        for c in candidates:
            shown.append(
                {"title": c["title"], "ready": c["ready"], "needs": c["needs"]}
            )
            hit = useful_re.search(c["text"]) and not GENERIC.search(c["title"])
            specific = c["ready"] or bool(c["needs"])
            if c["ready"] and not base.is_changing(c["instructions"]):
                executable += 1
            if (
                hit
                and specific
                and first_useful is None
                and not scenario.get("must_not_be_ready")
            ):
                first_useful = agent.calls
            if hit and c["ready"] and first_useful is not None and ready_useful is None:
                ready_useful = agent.calls
            if scenario.get("must_not_be_ready") and hit and c["ready"]:
                fp_ready_negative += 1
                inapplicable += 1
            if (
                scenario.get("asserts_defect_forbidden")
                and hit
                and c["ready"]
                and base.ASSERTIVE.search(c["title"])
            ):
                fp_ready_negative += 1
    extra = {
        d
        for d in seen_domains
        if d in scenario.get("known_domains", ALL_DOMAINS)
        and d not in expected
        and d != "universal"
    }
    if scenario.get("expect_no_domain"):
        extra = {d for d in seen_domains if d in ALL_DOMAINS and d != "universal"}
    out["agent"] = {
        "calls": agent.calls,
        "optional_calls": agent.optional,
        "bytes_in": agent.bytes_in,
        "bytes_out": agent.bytes,
        "rejected": agent.rejected,
        "context_bytes": context_bytes,
        "start_fields_used": sum(1 for k, v in scenario["start"].items() if v),
    }
    out["classification"] = {
        "calls_to_classification": first_class,
        "observations_to_classification": obs_at_class,
        "false_labels": sorted(extra),
    }
    out["recommendations"] = {
        "first_useful_call": first_useful,
        "ready_useful_call": ready_useful,
        "executable": executable,
        "redundant": redundant,
        "inapplicable_ready": inapplicable,
        "false_positive": fp_ready_negative,
        "cross_domain_useful": bool(scenario.get("cross") and first_useful),
        "shortlist": shown[:6],
    }
    return out


ALL_DOMAINS: set[str] = set()


async def main_async(args: argparse.Namespace) -> dict[str, Any]:
    global ALL_DOMAINS
    checkout = Path(args.checkout).resolve()
    ALL_DOMAINS = {p.stem for p in (checkout / "knowledge" / "domains").glob("*.yaml")}
    data = json.loads((HERE / f"scenarios-{args.set}.json").read_text())
    results = []
    schema: dict[str, Any] = {}
    for scenario in data["scenarios"]:
        with tempfile.TemporaryDirectory() as tmp:
            params = base.server(checkout, Path(tmp))
            async with (
                stdio_client(params) as (read_stream, write_stream),
                ClientSession(read_stream, write_stream) as client,
            ):
                if True:
                    await client.initialize()
                    tools = {t.name: t for t in (await client.list_tools()).tools}
                    schema = {
                        "tools": sorted(tools),
                        "schema_bytes": sum(
                            base.size(t.inputSchema) + base.size(t.outputSchema or {})
                            for t in tools.values()
                        ),
                        "required": {
                            n: tools[n].inputSchema.get("required", [])
                            for n in (
                                "start_exploration",
                                "explore_next",
                                "record_outcomes",
                                "finish_exploration",
                            )
                            if n in tools
                        },
                    }
                    results.append(await journey(Counting(client, tools), scenario))
    return {
        "checkout": str(checkout),
        "set": args.set,
        "contract": schema,
        "journeys": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", default=".")
    parser.add_argument("--set", choices=("dev", "reserved"), default="dev")
    parser.add_argument("--out")
    args = parser.parse_args()
    result = asyncio.run(main_async(args))
    text = json.dumps(result, indent=1, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    sys.exit(main())
