"""Ownership and preservation rules for the Codex configuration migration."""

import tomllib
from pathlib import Path

import pytest

from bugatlas.installation import artifacts, codex_config

UNRELATED = """# my settings
model = "gpt-5"

[mcp_servers.playwright]
command = "npx"
args = ["@playwright/mcp@latest"]

[profiles.fast]
model = "o4-mini"
"""
PYTHON = Path("/home/ana/.local/lib/bugatlas/slots/1.0-abc/bin/python3")


def without_bugatlas(text: str) -> dict[str, object]:
    data = tomllib.loads(text)
    data.get("mcp_servers", {}).pop("bugatlas", None)
    return data


@pytest.mark.parametrize(
    ("entry", "origin", "tail"),
    [
        ({"command": "bugatlas", "args": ["mcp", "serve"]}, "executable", []),
        (
            {
                "command": "C:\\Users\\A\\AppData\\Roaming\\uv\\tools\\bugatlas\\Scripts\\bugatlas.exe",
                "args": ["mcp", "serve", "--log-level", "INFO"],
            },
            "uv-tool",
            ["--log-level", "INFO"],
        ),
        (
            {
                "command": "uv",
                "args": [
                    "--directory",
                    "/src/BugAtlas",
                    "run",
                    "bugatlas",
                    "mcp",
                    "serve",
                ],
            },
            "source-checkout",
            [],
        ),
        (
            {"command": "uvx", "args": ["--from", "x.whl", "bugatlas", "mcp", "serve"]},
            "uvx",
            [],
        ),
        (
            {"command": "/opt/venv-a1/bin/bugatlas", "args": ["mcp", "serve"]},
            "managed-09.7",
            [],
        ),
        (
            {"command": str(PYTHON), "args": ["-I", "-m", "bugatlas", "mcp", "serve"]},
            "managed",
            [],
        ),
    ],
)
def test_recognizes_bugatlas_launches(
    entry: dict[str, object], origin: str, tail: list[str]
) -> None:
    launch = codex_config.recognize(entry)
    assert launch is not None
    assert (launch.origin, launch.server_args) == (origin, tail)


@pytest.mark.parametrize(
    "entry",
    [
        {"command": "node", "args": ["server.js"]},
        {"command": "bugatlas", "args": ["doctor"]},
        {"command": "uv", "args": ["run", "other", "mcp", "serve"]},
        {"command": "python", "args": ["-m", "other"]},
    ],
)
def test_does_not_claim_other_servers(entry: dict[str, object]) -> None:
    assert codex_config.recognize(entry) is None


def test_adds_entry_and_preserves_everything_else() -> None:
    entry = codex_config.desired_entry(PYTHON, None, None)
    updated = codex_config.apply(UNRELATED, entry)
    assert without_bugatlas(updated) == tomllib.loads(UNRELATED)
    assert updated.startswith(UNRELATED)
    assert codex_config.assess(updated).state == "managed"


def test_migrates_unmanaged_entry_keeping_env_and_settings() -> None:
    source = UNRELATED + (
        '\n[mcp_servers.bugatlas]\ncommand = "bugatlas"\nargs = ["mcp", "serve", "--log-level", "INFO"]\n'
        "startup_timeout_sec = 40\n\n[mcp_servers.bugatlas.env]\n"
        'BUGATLAS_SESSION_STORE = "/data/s.sqlite3"\n\n[profiles.slow]\nmodel = "x"\n'
    )
    assessment = codex_config.assess(source)
    assert assessment.state == "unmanaged"
    entry = codex_config.desired_entry(PYTHON, assessment.entry, assessment.launch)
    updated = codex_config.apply(source, entry)
    parsed = tomllib.loads(updated)
    assert parsed["mcp_servers"]["bugatlas"] == {
        "command": PYTHON.as_posix(),
        "args": ["-I", "-m", "bugatlas", "mcp", "serve", "--log-level", "INFO"],
        "startup_timeout_sec": 40,
        "env": {"BUGATLAS_SESSION_STORE": "/data/s.sqlite3"},
    }
    assert without_bugatlas(updated) == without_bugatlas(source)
    assert parsed["profiles"]["slow"] == {"model": "x"}


def test_source_checkout_cwd_is_dropped() -> None:
    source = '[mcp_servers.bugatlas]\ncommand = "uv"\nargs = ["run", "bugatlas", "mcp", "serve"]\ncwd = "/src/B"\n'
    assessment = codex_config.assess(source)
    assert assessment.launch and assessment.launch.checkout == "/src/B"
    entry = codex_config.desired_entry(PYTHON, assessment.entry, assessment.launch)
    assert "cwd" not in entry


def test_managed_block_is_replaced_in_place_and_removed() -> None:
    first = codex_config.apply(
        UNRELATED, codex_config.desired_entry(PYTHON, None, None)
    )
    other = Path("/x/slots/2.0/bin/python3")
    assessment = codex_config.assess(first)
    second = codex_config.apply(
        first, codex_config.desired_entry(other, assessment.entry, assessment.launch)
    )
    assert second.count(codex_config.BEGIN) == 1
    assert (
        tomllib.loads(second)["mcp_servers"]["bugatlas"]["command"] == other.as_posix()
    )
    removed = codex_config.apply(second, None)
    assert tomllib.loads(removed) == tomllib.loads(UNRELATED)
    assert codex_config.assess(removed).state == "absent"


def test_windows_line_endings_are_kept() -> None:
    source = UNRELATED.replace("\n", "\r\n")
    updated = codex_config.apply(source, codex_config.desired_entry(PYTHON, None, None))
    assert "\r\n" in updated and "\n" not in updated.replace("\r\n", "")


def test_foreign_entry_is_reported_not_claimed() -> None:
    assessment = codex_config.assess('[mcp_servers.bugatlas]\ncommand = "node"\n')
    assert assessment.state == "foreign"
    assert "not a recognized BugAtlas launch" in assessment.detail


@pytest.mark.parametrize(
    "source",
    [
        'mcp_servers = { bugatlas = { command = "bugatlas", args = ["mcp", "serve"] } }\n',
        '[mcp_servers]\nbugatlas.command = "bugatlas"\nbugatlas.args = ["mcp", "serve"]\n',
    ],
)
def test_inline_or_dotted_entries_are_ambiguous(source: str) -> None:
    assessment = codex_config.assess(source)
    with pytest.raises(codex_config.AmbiguousConfig):
        codex_config.apply(
            source,
            codex_config.desired_entry(PYTHON, assessment.entry, assessment.launch),
        )


@pytest.mark.parametrize(
    "source",
    [
        "[mcp_servers.bugatlas\n",
        f"{codex_config.BEGIN}\n",
        f"{codex_config.END}\n{codex_config.BEGIN}\n",
    ],
)
def test_invalid_or_incomplete_configuration_is_refused(source: str) -> None:
    with pytest.raises(codex_config.AmbiguousConfig):
        codex_config.assess(source)


def test_other_bugatlas_entries_are_listed_but_untouched() -> None:
    source = (
        UNRELATED
        + '\n[mcp_servers.bugatlas-dev]\ncommand = "bugatlas"\nargs = ["mcp", "serve"]\n'
    )
    assessment = codex_config.assess(source)
    assert assessment.other_entries == ["bugatlas-dev"]
    updated = codex_config.apply(source, codex_config.desired_entry(PYTHON, None, None))
    assert (
        tomllib.loads(updated)["mcp_servers"]["bugatlas-dev"]["command"] == "bugatlas"
    )


@pytest.mark.parametrize(
    ("left", "right", "order"),
    [
        ("0.2.0", "0.1.0", 1),
        ("0.1.0.dev1", "0.1.0", -1),
        ("0.1.0.dev1", "0.1.0a1", -1),
        ("0.1.0rc1", "0.1.0", -1),
        ("1.0", "1.0.0", 0),
        ("0.1.0.dev2", "0.1.0.dev10", -1),
    ],
)
def test_version_order(left: str, right: str, order: int) -> None:
    assert artifacts.compare_versions(left, right) == order


def test_unparseable_versions_are_not_ordered() -> None:
    assert artifacts.compare_versions("main", "0.1.0") is None
