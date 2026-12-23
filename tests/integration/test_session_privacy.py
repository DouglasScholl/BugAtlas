"""An operator can delete what was saved, and common credentials never get in."""

import asyncio
import json
import sqlite3
import time
from pathlib import Path

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.cli import main
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.sessions.models import credential_paths
from bugatlas.telemetry import TelemetryStore, TelemetryUnavailable

ROOT = Path(__file__).resolve().parents[2]
MARK = "MARCADOR084"
FAKE = {
    "github": "ghp_" + "FAKE084abcdefghijklmnop0123",
    "github_fine": "github_pat_" + "FAKE084abcdefghijklmnop0123",
    "generic_sk": "sk-" + "fake-0123456789abcdefgh",
    "jwt": "eyJ" + "hbGciOiJI.eyJmYWtlIjoiMSJ9.c2ln",
    "aws": "AKIA" + "FAKE0123FAKE0123",
    "senha": "senha: fake123",
    "chave": "Chave de API = fake123",
    "token": "token de acesso: fake123",
}


def server(folder: Path):
    return create_server(
        ServerConfig(
            root=ROOT / "knowledge",
            index=folder / "i.db",
            session_store=folder / "sessions.sqlite3",
            tool_profile="routine-3",
        )
    )


async def saved(client, note: str) -> str:
    started = await client.call_tool(
        "start_exploration",
        {
            "objective": f"Testar pedidos {note}",
            "environment": "Lab",
            "plan": [
                {"target": "Pedidos", "component": "form", "operations": ["update"]}
            ],
        },
    )
    sid = started.structuredContent["session_id"]
    answer = await observe(client, sid, f"Total mostra 10 e a lista soma 12 {note}")
    assert not answer.isError, answer.content
    return sid


async def observe(client, sid: str, text: str):
    return await client.call_tool(
        "explore_next",
        {
            "session_id": sid,
            "observations": [
                {
                    "text": text,
                    "target": "Pedidos",
                    "component": "form",
                    "operation": "update",
                }
            ],
            "limit": 3,
        },
    )


def two_sessions(folder: Path) -> tuple[str, str]:
    async def body() -> tuple[str, str]:
        async with create_connected_server_and_client_session(server(folder)) as client:
            return await saved(client, MARK), await saved(client, "OUTRA")

    return asyncio.run(body())


def rows(path: Path, sid: str) -> int:
    with sqlite3.connect(path) as db:
        return db.execute(
            "SELECT COUNT(*) FROM offers WHERE session_id=?", (sid,)
        ).fetchone()[0]


def test_a_routine_three_session_is_listed_and_deleted_without_a_trace(
    tmp_path, capsys
):
    sid, other = two_sessions(tmp_path)
    sessions, offers = (
        tmp_path / "sessions.sqlite3",
        tmp_path / "offers-routine-3.sqlite3",
    )
    command = ["sessions", "--store", str(sessions)]
    assert MARK.encode() in offers.read_bytes()
    kept = rows(offers, other)
    assert kept

    assert main([*command, "list"]) == 0
    assert sid in capsys.readouterr().out
    assert main([*command, "show", sid]) == 0
    revision = str(json.loads(capsys.readouterr().out)["revision"])

    # A wrong confirmation or revision touches neither database.
    before = sessions.read_bytes(), offers.read_bytes()
    assert (
        main([*command, "delete", sid, "--revision", revision, "--confirm", other]) == 1
    )
    assert main([*command, "delete", sid, "--revision", "99", "--confirm", sid]) == 1
    assert (sessions.read_bytes(), offers.read_bytes()) == before

    assert (
        main([*command, "delete", sid, "--revision", revision, "--confirm", sid]) == 0
    )
    assert '"cleared"' in capsys.readouterr().out
    for path in (sessions, offers):
        content = path.read_bytes()
        assert MARK.encode() not in content and sid.encode() not in content
    assert rows(offers, other) == kept
    assert main([*command, "report", other]) == 0
    # The append-only guard is back.
    with (
        sqlite3.connect(offers) as db,
        pytest.raises(sqlite3.IntegrityError, match="append-only"),
    ):
        db.execute("DELETE FROM offers")


def test_deletion_stops_when_the_suggestion_cache_is_elsewhere(tmp_path, capsys):
    sid, _ = two_sessions(tmp_path)
    moved = tmp_path / "elsewhere.sqlite3"
    (tmp_path / "offers-routine-3.sqlite3").rename(moved)
    command = ["sessions", "--store", str(tmp_path / "sessions.sqlite3")]
    main([*command, "show", sid])
    revision = str(json.loads(capsys.readouterr().out)["revision"])
    delete = ["delete", sid, "--revision", revision, "--confirm", sid]

    assert main([*command, *delete]) == 1
    assert "offer_store_not_found" in capsys.readouterr().err
    assert main([*command, "show", sid]) == 0
    assert main([*command, "--offer-store", str(moved), *delete]) == 0
    assert MARK.encode() not in moved.read_bytes()


def test_the_profile_flag_finds_the_default_database(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("BUGATLAS_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("BUGATLAS_SESSION_STORE", raising=False)
    assert main(["sessions", "--tool-profile", "routine-3", "list"]) == 1
    assert "store_not_found" in capsys.readouterr().err
    (tmp_path / "routine-3").mkdir()
    sid, _ = two_sessions(tmp_path / "routine-3")
    assert main(["sessions", "--tool-profile", "routine-3", "list"]) == 0
    assert sid in capsys.readouterr().out
    assert main(["sessions", "list"]) == 0
    printed = capsys.readouterr()
    assert sid not in printed.out and "--tool-profile routine-3" in printed.err


def test_common_credentials_are_refused_without_repeating_them(tmp_path):
    async def body() -> None:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid = await saved(client, MARK)
            for name, secret in FAKE.items():
                answer = await observe(client, sid, f"Tela mostra {secret} no topo")
                shown = answer.content[0].text
                assert answer.isError, name
                assert "prohibited_credential_like_content" in shown, shown
                assert "observations.0.text" in shown, shown
                assert secret not in shown and "FAKE084" not in shown

    asyncio.run(body())
    for path in tmp_path.iterdir():
        assert b"FAKE084" not in path.read_bytes()


@pytest.mark.parametrize(
    "text",
    [
        "senha incorreta mostra erro genérico",
        "Campo de senha aceita 3 caracteres",
        "sk-learn e sk-learn-compatible-estimators na lista",
        "risk-assessment-2024-full-report aparece duas vezes",
        "token de acesso expirado volta ao login",
        "Pedido AKIA-10 sem total",
        "maria@example.com e 000.000.000-00 no cadastro",
    ],
)
def test_ordinary_text_is_not_a_credential(text):
    assert credential_paths({"text": text}) == []


def test_a_session_saved_before_the_filter_stays_readable(tmp_path, capsys):
    sid, _ = two_sessions(tmp_path)
    old = f"{MARK} {FAKE['github']}"
    with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
        changed = db.execute(
            "UPDATE observations SET document=replace(document, ?, ?) WHERE session_id=?",
            (MARK, old, sid),
        ).rowcount
    db.close()
    assert changed == 1

    async def body() -> None:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            answer = await client.call_tool(
                "explore_next", {"session_id": sid, "limit": 3}
            )
            assert not answer.isError, answer.content

    asyncio.run(body())
    command = ["sessions", "--store", str(tmp_path / "sessions.sqlite3")]
    export = tmp_path / "export.json"
    assert main([*command, "export", sid, "--file", str(export)]) == 0
    assert FAKE["github"] in export.read_text("utf-8")


def test_a_locked_telemetry_file_costs_one_short_wait(tmp_path):
    store = TelemetryStore(tmp_path / "t.db")
    call = {
        "tool_name": "explore_next",
        "duration_ms": 1.0,
        "result": "accepted",
        "error_category": None,
        "session_id": None,
        "request_bytes": 1,
        "response_bytes": 1,
    }
    lock = sqlite3.connect(tmp_path / "t.db", isolation_level=None)
    lock.execute("BEGIN IMMEDIATE")
    started = time.monotonic()
    for _ in range(20):
        with pytest.raises(TelemetryUnavailable):
            store.record_call(**call)
    assert time.monotonic() - started < 1.5  # 20 waits would take 4 s.
    lock.execute("ROLLBACK")
    lock.close()
    store._paused_until = 0.0
    store.record_call(**call)
    assert store.storage_status()["event_recording_failures"] == 20


def test_a_credential_used_as_a_field_name_is_not_repeated(tmp_path, capsys):
    secret = FAKE["github"]
    source = tmp_path / "observations.json"
    source.write_text(json.dumps({"context": {secret: secret}}), encoding="utf-8")
    command = ["sessions", "--store", str(tmp_path / "cli.sqlite3"), "observe"]
    assert main([*command, "SES-" + "0" * 32, "--file", str(source)]) == 1
    printed = capsys.readouterr()
    assert "context.<invalid-key>" in printed.err
    assert secret not in printed.err + printed.out

    async def body() -> None:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid = await saved(client, MARK)
            answer = await client.call_tool(
                "explore_next", {"session_id": sid, "observations": [{secret: secret}]}
            )
            assert answer.isError and secret not in answer.content[0].text

    asyncio.run(body())
