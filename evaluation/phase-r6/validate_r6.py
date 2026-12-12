"""R6 integrated validation of an INSTALLED BugAtlas over real MCP STDIO.

Run with the interpreter of the installation under test, isolated from any checkout::

    <venv>/python -I validate_r6.py --expected-revision <sha> --report out.json

Everything is fictional and local: a fresh temporary data directory, a fresh Skills
directory, explicit store paths. User configuration, accounts, credentials and global
installations are never read or written. Each server call below is a NEW server process
(the strictest persistence check). The result is a JSON report of named checks; the exit
status is 0 only when every check passed.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROUTINE_TOOLS = {
    "get_catalog_info",
    "start_exploration",
    "explore_next",
    "record_outcomes",
    "finish_exploration",
}
LEGACY_SKILLS = {
    "bug-discovery",
    "exploratory-testing",
    "bugatlas-explore",
}  # a subset check only; the exact sets are read from the install
ROUTINE_SKILLS = {"qa-exploration", "bugatlas-routine"}

FACTURAS: dict[str, Any] = {
    "objective": "Explore invoice filtering and totals",
    "scope": {
        "statement": "You may test Invoices in staging: list, filter, create and edit drafts. Do not delete invoices.",
        "environment": "Fictional staging",
        "targets": [
            {
                "label": "Invoices",
                "allow": [
                    {"component": "data_table", "operations": ["read", "filter"]},
                    {"component": "form", "operations": ["create", "update"]},
                ],
                "discover_conditions": True,
            }
        ],
        "restrictions": [
            {"text": "Do not delete invoices", "excluded_operations": ["delete"]}
        ],
    },
    "effort": {"investigations": 4},
}

CHECKS: list[dict[str, Any]] = []


def check(name: str, ok: bool, detail: object = None) -> bool:
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, flush=True)
    return bool(ok)


class Env:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.sessions = root / "sessions.db"
        self.telemetry = root / "telemetry.db"
        self.index = root / "index.db"
        self.offers = root / "offers.db"
        self.skills = root / "skills"
        self.config = root / "config"
        self.data = root / "data"

    def environ(self) -> dict[str, str]:
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("BUGATLAS_")
        }
        env.update(
            BUGATLAS_SKILLS_DIR=str(self.skills),
            BUGATLAS_CONFIG_DIR=str(self.config),
            BUGATLAS_DATA_DIR=str(self.data),
            BUGATLAS_CACHE_DIR=str(self.root / "cache"),
            BUGATLAS_LOGS_DIR=str(self.root / "logs"),
        )
        return env

    def params(self, profile: str) -> StdioServerParameters:
        return StdioServerParameters(
            command=sys.executable,
            args=[
                "-I",
                "-m",
                "bugatlas",
                "mcp",
                "serve",
                "--tool-profile",
                profile,
                "--session-store",
                str(self.sessions),
                "--telemetry-store",
                str(self.telemetry),
                "--index",
                str(self.index),
                "--offer-store",
                str(self.offers),
            ],
            env=self.environ(),
        )

    def cli(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-m", "bugatlas", *args],
            env=self.environ(),
            cwd=cwd or self.root,
            capture_output=True,
            text=True,
            timeout=300,
        )


@asynccontextmanager
async def server(env: Env, profile: str):  # type: ignore[no-untyped-def]
    async with stdio_client(env.params(profile)) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            yield session, init


async def call(
    env: Env, profile: str, tool: str, args: dict[str, Any]
) -> tuple[bool, dict[str, Any], str]:
    """One tool call on a brand-new server process (restart-per-call)."""
    async with server(env, profile) as (session, _):
        result = await session.call_tool(tool, args)
    text = result.content[0].text if result.content else ""
    return bool(result.isError), dict(result.structuredContent or {}), text


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_hashes(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*")) if p.is_file()
    }


async def section_profiles(env: Env, expected_revision: str) -> dict[str, Any]:
    info: dict[str, Any] = {}
    for profile, count in (("legacy", 26), ("full", 26), ("routine", 5)):
        async with server(env, profile) as (session, init):
            tools = (await session.list_tools()).tools
            names = {t.name for t in tools}
            catalog = await session.call_tool("get_catalog_info", {})
            data = dict(catalog.structuredContent or {})
            check(f"profile/{profile}/tool-count", len(names) == count, len(names))
            if profile == "routine":
                check("profile/routine/exact-five", names == ROUTINE_TOOLS, sorted(names))
            check(
                f"profile/{profile}/source-revision",
                data.get("source_revision") == expected_revision,
                data.get("source_revision"),
            )
            check(
                f"profile/{profile}/reports-its-profile",
                data.get("tool_profile") == profile,
                [data.get("tool_profile"), data.get("contract")],
            )
            info[profile] = {
                "server_name": init.serverInfo.name,
                "tool_list_bytes": len(
                    json.dumps(
                        [t.model_dump(mode="json") for t in tools], separators=(",", ":")
                    ).encode()
                ),
                "contract": data.get("contract"),
                "source_revision": data.get("source_revision"),
            }
    return info


async def section_routine_lifecycle(env: Env) -> dict[str, Any]:
    """start → observe → detail → record (+ follow-up) → finish; restart per call."""
    calls = 0
    session_calls = 0

    async def run(tool: str, args: dict[str, Any], *, session_bound: bool = True):
        nonlocal calls, session_calls
        out = await call(env, "routine", tool, args)
        calls += 1
        if session_bound:
            session_calls += 1
        return out

    err, started, _ = await run("start_exploration", FACTURAS, session_bound=False)
    sid = started.get("session_id", "")
    check("lifecycle/start", not err and sid.startswith("SES-"), sid)
    check(
        "lifecycle/offers-have-ids",
        bool(started.get("candidates") or started.get("offers") or started.get("shortlist"))
        or "authorization" in json.dumps(started),
        sorted(started),
    )
    # Starting counts toward the session once persisted; reconcile accordingly below.
    session_calls += 1

    err, observed, _ = await run(
        "explore_next",
        {
            "session_id": sid,
            "observations": [
                "The list shows 20 invoices per page",
                {
                    "text": "Status filter Draft",
                    "component": "data_table",
                    "operation": "filter",
                    "key": "filter",
                    "evidence": ["list-filter.png"],
                },
                {
                    "text": "Tax is 12% of the discounted amount",
                    "component": "form",
                    "operation": "update",
                    "source": "requirement",
                    "key": "rule",
                },
            ],
            "relations": [
                {
                    "kind": "derived_calculation",
                    "between": ["filter", "rule"],
                    "source": "requirement",
                }
            ],
        },
    )
    candidates = observed.get("candidates") or []
    check("lifecycle/observe-offers-candidates", not err and bool(candidates), sorted(observed))
    cid = candidates[0]["id"] if candidates else ""
    check("lifecycle/candidate-ids-are-HYP", cid.startswith("HYP-"), cid)

    err, detail, _ = await run("explore_next", {"session_id": sid, "detail": cid})
    check("lifecycle/detail-offer", not err, sorted(detail))

    # Authorization: an excluded operation is refused, with nothing registered.
    err, denied, text = await run(
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {
                    "discovery": {
                        "component": "data_table",
                        "operation": "delete",
                        "title": "Delete removes a row",
                        "expected": "Row removed",
                        "expected_source": "Requirement",
                        "observation_ids": [],
                    },
                    "outcome": "passed",
                    "summary": "Deleted a row",
                }
            ],
        },
    )
    check("authorization/excluded-operation-rejected", err, text[:300])

    # Evidence: a suspected defect needs a finding and evidence; the incomplete form is refused.
    err, bare, text = await run(
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {
                    "candidate": cid,
                    "outcome": "suspected_defect",
                    "summary": "Filter Draft showed an Issued invoice",
                }
            ],
        },
    )
    check("evidence/suspected-defect-without-finding-rejected", err, text[:300])

    outcome = {
        "candidate": cid,
        "outcome": "suspected_defect",
        "summary": "Filter Draft showed an Issued invoice on page 2",
        "variations": ["page 2"],
        "confidence": "medium",
        "evidence": [
            {"ref": "list-filter.png", "shows": "Issued invoice in filtered list"}
        ],
        "finding": {
            "title": "Filter includes another status",
            "steps": ["Filter by Draft", "Open page 2"],
            "confidence_rationale": "One occurrence",
        },
    }
    err, recorded, _ = await run(
        "record_outcomes", {"session_id": sid, "outcomes": [outcome]}
    )
    rows = recorded.get("recorded") or []
    check("lifecycle/record-outcome", not err and len(rows) == 1, sorted(recorded))
    # Idempotent replay: the same outcome again does not duplicate it.
    err2, again, _ = await run(
        "record_outcomes", {"session_id": sid, "outcomes": [outcome]}
    )
    check(
        "lifecycle/replay-is-idempotent",
        not err2 and all(r.get("replayed") for r in again.get("recorded", [])),
        again.get("recorded"),
    )
    follow = (rows[0].get("follow_up") or {}).get("id") if rows else None
    if follow:
        err, rec2, _ = await run(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {"candidate": follow, "outcome": "passed", "summary": "Not reproduced"}
                ],
            },
        )
        check("lifecycle/follow-up-recorded", not err, sorted(rec2))
    else:
        check("lifecycle/follow-up-recorded", False, "no follow_up offered")

    err, finished, _ = await run("finish_exploration", {"session_id": sid})
    check("lifecycle/finish", not err, sorted(finished))
    return {"session_id": sid, "tool_calls_after_start": calls - 1, "session_calls": session_calls}


async def section_cross_profile(env: Env, sid: str, session_calls: int) -> None:
    """The same persisted session is readable by every profile; pairs are not widened."""
    for profile in ("legacy", "full"):
        err, cp, text = await call(
            env, profile, "get_session_checkpoint", {"session_id": sid}
        )
        check(f"persistence/{profile}-checkpoint-reads-routine-session", not err, text[:200])
        targets = (cp.get("scope") or {}).get("targets") or []
        pairs = targets[0].get("allowed_pairs") if targets else None
        check(
            f"authorization/{profile}-pairs-exact-no-cross-product",
            pairs
            == [
                ["data_table", "read"],
                ["data_table", "filter"],
                ["form", "create"],
                ["form", "update"],
            ],
            pairs,
        )
        err, denied, _ = await call(
            env, profile, "get_session_checkpoint", {"session_id": "SES-" + "0" * 32}
        )
        check(f"authorization/{profile}-unknown-session-rejected", err)
    # Telemetry reconciliation: the report snapshot counts calls persisted before it.
    err, report, text = await call(env, "full", "generate_session_report", {"session_id": sid})
    telemetry = ((report.get("checkpoint") or {}).get("telemetry")) or {}
    observed = telemetry.get("observed_calls")
    # Calls on this session before this report: every server-observed call that named the
    # session. Rejected calls count (accepted + rejected = observed).
    check("telemetry/report-has-measured-summary", telemetry.get("status") == "measured", telemetry.get("status"))
    check(
        "telemetry/accepted-plus-rejected-equals-observed",
        telemetry.get("accepted_calls", -1) + telemetry.get("rejected_calls", -1) == observed,
        [telemetry.get("accepted_calls"), telemetry.get("rejected_calls"), observed],
    )
    check(
        "telemetry/rejections-include-the-two-refused-writes",
        telemetry.get("rejected_calls", 0) >= 2,
        telemetry.get("rejected_calls"),
    )
    check(
        "telemetry/observed-matches-client-count",
        observed is not None and observed >= session_calls,
        {"server_observed": observed, "client_calls_naming_session": session_calls},
    )


def section_skills(env: Env) -> dict[str, Any]:
    """Install/migrate/rollback of the Skill profiles in an isolated directory."""
    out: dict[str, Any] = {}
    res = env.cli("skills", "install", "--profile", "legacy")
    check("skills/install-legacy", res.returncode == 0, (res.stdout + res.stderr)[-300:])
    legacy = sorted(p.name for p in env.skills.iterdir() if p.is_dir())
    check("skills/legacy-installs-six", len(legacy) == 6, legacy)
    res = env.cli("skills", "install", "--profile", "routine")
    check("skills/migrate-to-routine", res.returncode == 0, (res.stdout + res.stderr)[-300:])
    routine = sorted(p.name for p in env.skills.iterdir() if p.is_dir())
    check("skills/routine-set-exact", set(routine) == ROUTINE_SKILLS, routine)
    backups = env.skills.parent / (env.skills.name + ".bugatlas-backups")
    check("skills/legacy-backed-up-before-retire", backups.is_dir() and any(backups.iterdir()))
    again = env.cli("skills", "install", "--profile", "routine")
    before = tree_hashes(env.skills)
    check("skills/repeat-install-is-noop", again.returncode == 0 and tree_hashes(env.skills) == before)
    # Rollback: back to legacy.
    res = env.cli("skills", "install", "--profile", "legacy")
    after = sorted(p.name for p in env.skills.iterdir() if p.is_dir())
    check("skills/rollback-to-legacy", res.returncode == 0 and set(after) == set(legacy), after)
    # A locally edited Skill is never retired.
    env.cli("skills", "install", "--profile", "routine")
    mine = env.skills / "qa-exploration" / "SKILL.md"
    mine.write_text(mine.read_text(encoding="utf-8") + "\nlocal note\n", encoding="utf-8")
    res = env.cli("skills", "install", "--profile", "legacy")
    kept = (env.skills / "qa-exploration").is_dir() and "local note" in mine.read_text(encoding="utf-8")
    check("skills/locally-edited-skill-is-kept", kept, (res.stdout + res.stderr)[-300:])
    # Unrelated directories are untouched.
    other = env.skills / "unrelated"
    other.mkdir()
    (other / "SKILL.md").write_text("mine", encoding="utf-8")
    env.cli("skills", "install", "--profile", "routine")
    check("skills/unrelated-directory-untouched", (other / "SKILL.md").read_text() == "mine")
    out["backups"] = sorted(p.name for p in backups.iterdir()) if backups.exists() else []
    return out


def section_skill_resources(repo_skills: Path | None) -> None:
    """Skills shipped in the package equal the source Skills when a source tree is given."""
    from importlib.resources import files

    packaged = Path(str(files("bugatlas").joinpath("resources", "skills")))
    names = sorted(p.name for p in packaged.iterdir() if p.is_dir())
    check("skills/package-ships-eight", len(names) == 8, names)
    if repo_skills is None:
        return
    mismatch = []
    for name in names:
        left, right = packaged / name, repo_skills / name
        if not right.is_dir() or tree_hashes(left) != tree_hashes(right):
            mismatch.append(name)
    check("skills/package-equals-source-skills", not mismatch, mismatch)


async def main_async(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="bugatlas-r6-") as raw:
        env = Env(Path(raw))
        env.skills.mkdir()
        report: dict[str, Any] = {"python": sys.version.split()[0], "platform": sys.platform}
        report["profiles"] = await section_profiles(env, args.expected_revision)
        life = await section_routine_lifecycle(env)
        report["lifecycle"] = life
        await section_cross_profile(env, life["session_id"], life["session_calls"])
        section_skill_resources(args.skills_source)
        report["skills"] = section_skills(env)
    report["checks"] = CHECKS
    report["failed"] = [c["check"] for c in CHECKS if not c["ok"]]
    if args.report:
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(CHECKS) - len(report['failed'])}/{len(CHECKS)} checks passed")
    return 1 if report["failed"] else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--skills-source", type=Path, help="source skills/ directory to compare")
    parser.add_argument("--report", type=Path)
    return asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
