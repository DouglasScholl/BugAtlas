"""R5: the shipped Skills match the routine-2 contract and their byte budgets."""

import asyncio
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator
from markdown_it import MarkdownIt
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.skills import LEGACY_SKILLS, validate_skills

REPO = Path(__file__).resolve().parents[2]
QA = REPO / "skills/qa-exploration"
ADAPTER = REPO / "skills/bugatlas-routine"
REFERENCE = ADAPTER / "references/routine-contract.md"
QA_BUDGET = 6000
ADAPTER_BUDGET = 3000
ROUTINE_TOOLS = (
    "get_catalog_info",
    "start_exploration",
    "explore_next",
    "record_outcomes",
    "finish_exploration",
)


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _tree(root: Path) -> str:
    return "\n".join(_text(p) for p in sorted(root.rglob("*.md")))


def test_byte_budgets_are_utf8_bytes() -> None:
    assert len((QA / "SKILL.md").read_bytes()) <= QA_BUDGET
    assert len((ADAPTER / "SKILL.md").read_bytes()) <= ADAPTER_BUDGET


def test_methodology_names_no_bugatlas_tools_or_protocol() -> None:
    corpus = _tree(QA).lower()
    forbidden = [
        *ROUTINE_TOOLS,
        "bugatlas",
        "mcp",
        "record_outcomes",
        "session_id",
        "hyp-",
        "obs-",
        "playwright",
    ]
    assert [word for word in forbidden if word in corpus] == []
    # No snake_case tool-like identifiers at all.
    assert not re.findall(r"\b[a-z]+_[a-z_]+\b", corpus.replace("_", "_"))


def test_methodology_teaches_the_required_topics() -> None:
    body = _text(QA / "SKILL.md").lower()
    for topic in (
        "functional significance",
        "relationship",
        "invariant",
        "vary",
        "depth",
        "oracle",
        "evidence",
        "stop",
        "never claim full coverage",
        "passed",
        "suspected",
        "confirmed",
        "blocked",
        "inconclusive",
    ):
        assert topic in body, topic


LEGACY_KNOWLEDGE = {
    "observed",  # provenance classes (context-analysis)
    "equivalence",
    "boundaries",
    "derived",
    "persistence",
    "oracle",
    "innocent explanations|cache",
    "intermittent",
    "closing review",
    "lifecycle",
    "depth ladder",
    "budget",
    "not a quota|not quotas",
    "root cause",
    "requirement ambiguity",
    "absent",
    "network",
    "reopen",
    "sequence",
}


def test_methodology_preserves_legacy_knowledge() -> None:
    corpus = _tree(QA).lower()
    for pattern in LEGACY_KNOWLEDGE:
        assert re.search(pattern, corpus), pattern


def test_legacy_skills_still_ship_and_all_skills_validate() -> None:
    result = validate_skills(REPO / "skills")
    assert not result.issues and result.count == 8
    for name in LEGACY_SKILLS:
        assert (REPO / "skills" / name / "SKILL.md").is_file()
    for skill in (QA, ADAPTER):
        assert not validate_skills(skill, standalone=True).issues


def test_adapter_only_names_routine_tools() -> None:
    body = _text(ADAPTER / "SKILL.md") + _text(REFERENCE)
    used = set(re.findall(r"`([a-z]+_[a-z_]+)`", body))
    tools = set(ROUTINE_TOOLS)
    assert tools <= used
    legacy_tools = {
        "get_hypotheses",
        "create_session",
        "register_investigation",
        "explore_next_v1",
        "get_session_checkpoint",
    }
    assert not legacy_tools & used


def _examples() -> list[tuple[str, dict]]:
    tokens = MarkdownIt("commonmark").parse(_text(REFERENCE))
    found = [
        (token.info.split()[1], json.loads(token.content))
        for token in tokens
        if token.type == "fence" and token.info.startswith("json ")
    ]
    assert len(found) == 6
    return found


def _config(tmp_path: Path) -> ServerConfig:
    return ServerConfig(
        root=REPO / "knowledge",
        index=tmp_path / "k.db",
        session_store=tmp_path / "s.db",
        offer_store=tmp_path / "o.db",
        tool_profile="routine",
    )


def test_every_example_validates_against_live_input_schema(tmp_path: Path) -> None:
    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert set(tools) == set(ROUTINE_TOOLS)
            for name, payload in _examples():
                Draft202012Validator(tools[name].inputSchema).validate(payload)

    asyncio.run(run())


def _swap(value, mapping):
    if isinstance(value, str):
        return mapping.get(value, value)
    if isinstance(value, list):
        return [_swap(v, mapping) for v in value]
    if isinstance(value, dict):
        return {k: _swap(v, mapping) for k, v in value.items()}
    return value


def test_documented_flow_runs_against_the_real_server(tmp_path: Path) -> None:
    examples = _examples()
    first = {name: payload for name, payload in reversed(examples)}

    async def call(client, name, args):
        result = await client.call_tool(name, args)
        assert not result.isError, result.content
        return result.structuredContent

    async def run() -> None:
        async with create_connected_server_and_client_session(
            create_server(_config(tmp_path))
        ) as client:
            info = await call(client, "get_catalog_info", {})
            assert info["contract"] == "routine-2"
            started = await call(
                client, "start_exploration", first["start_exploration"]
            )
            sid = started["session_id"]
            placeholder = "SES-" + "0" * 32
            explore = [p for n, p in examples if n == "explore_next"]
            explored = await call(
                client, "explore_next", _swap(explore[0], {placeholder: sid})
            )
            offers = explored["candidates"]
            assert offers
            ids = [c["id"] for c in offers]
            detail = await call(
                client,
                "explore_next",
                _swap(explore[1], {placeholder: sid, "HYP-" + "0" * 24: ids[0]}),
            )
            assert detail
            scope_page = await call(
                client, "explore_next", _swap(explore[2], {placeholder: sid})
            )
            assert scope_page["scope_view"]["items"]
            assert (
                scope_page["scope_view"]["digest"] == started["authorization"]["digest"]
            )
            obs = [v for v in explored["saved"]["ids"].values()]
            mapping = {
                placeholder: sid,
                "HYP-" + "0" * 24: ids[0],
                "OBS-" + "0" * 24: obs[0],
            }
            payload = next(p for n, p in examples if n == "record_outcomes")
            recorded = await call(client, "record_outcomes", _swap(payload, mapping))
            assert len(recorded["recorded"]) == 2, recorded
            done = await call(
                client,
                "finish_exploration",
                _swap(first["finish_exploration"], {placeholder: sid}),
            )
            assert done["status"] in {"completed", "completed_with_gaps"}

    asyncio.run(run())
