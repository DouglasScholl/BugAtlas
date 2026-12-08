"""Install built distributions into isolated environments outside the checkout."""

from __future__ import annotations

import json
import locale
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import venv
from pathlib import Path


def run(
    command: list[str], *, cwd: Path, env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command, cwd=cwd, env=env, check=False, text=True, capture_output=True
    )
    if result.returncode:
        user_home = os.environ.get("USERPROFILE") or os.environ.get("HOME")
        runner_temp = os.environ.get("RUNNER_TEMP") or os.environ.get("TEMP")
        details = {
            "platform": sys.platform,
            "python": sys.version.split()[0],
            "cwd": cwd.name,
            "locale_encoding": locale.getpreferredencoding(False),
            "stdout_encoding": getattr(sys.stdout, "encoding", None),
            "stderr_encoding": getattr(sys.stderr, "encoding", None),
        }
        safe_command = _sanitize(repr(command), user_home, runner_temp)
        raise RuntimeError(
            f"smoke command failed (exit {result.returncode})\n"
            f"environment: {json.dumps(details, sort_keys=True)}\n"
            f"command: {safe_command}\n"
            f"stdout:\n{_sanitize(result.stdout, user_home, runner_temp)[-12000:]}\n"
            f"stderr:\n{_sanitize(result.stderr, user_home, runner_temp)[-12000:]}"
        )
    return result


def _sanitize(value: str, user_home: str | None, runner_temp: str | None) -> str:
    if user_home:
        value = value.replace(user_home, "<user-home>")
    if runner_temp:
        value = value.replace(runner_temp, "<runner-temp>")
    value = re.sub(
        r"(?i)(authorization:\s*(?:bearer|basic)\s+)\S+", r"\1<redacted>", value
    )
    value = re.sub(r"(?i)\bgh[pousr]_[A-Za-z0-9_]{20,}\b", "<redacted-token>", value)
    return value


def executable(environment: Path, name: str) -> Path:
    return (
        environment
        / ("Scripts" if os.name == "nt" else "bin")
        / (f"{name}.exe" if os.name == "nt" else name)
    )


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    distributions = root / "dist"
    archives = [
        *sorted(distributions.glob("*.whl")),
        *sorted(distributions.glob("*.tar.gz")),
    ]
    if len(archives) != 2:
        raise SystemExit(
            "expected exactly one wheel and one source distribution in dist/"
        )

    with tempfile.TemporaryDirectory(prefix="BugAtlas Install Ω ") as temporary:
        base = Path(temporary)
        working = base / "unrelated working directory with spaces Ω"
        working.mkdir()
        for archive in archives:
            environment = base / (
                "wheel environment" if archive.suffix == ".whl" else "sdist environment"
            )
            venv.EnvBuilder(with_pip=True).create(environment)
            python = executable(environment, "python")
            run(
                [
                    str(python),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    str(archive),
                ],
                cwd=working,
                env=os.environ.copy(),
            )
            cli = executable(environment, "bugatlas")
            env = os.environ.copy()
            for kind in ("CONFIG", "DATA", "CACHE", "LOGS"):
                env[f"BUGATLAS_{kind}_DIR"] = str(base / f"{kind} storage Ω")
            env["BUGATLAS_SESSION_STORE"] = str(
                base / "Data storage Ω" / "sessions.sqlite3"
            )
            index_started = time.perf_counter()
            run([str(cli), "index", "build"], cwd=working, env=env)
            index_seconds = time.perf_counter() - index_started
            run([str(cli), "knowledge", "validate"], cwd=working, env=env)
            run(
                [str(cli), "knowledge", "search", "--query", "concurrent update race"],
                cwd=working,
                env=env,
            )
            run([str(cli), "knowledge", "rules", "validate"], cwd=working, env=env)
            run(
                [
                    str(cli),
                    "hypotheses",
                    "generate",
                    "--objective",
                    "Check a synthetic dependent field after an update",
                    "--format",
                    "json",
                ],
                cwd=working,
                env=env,
            )
            run([str(cli), "skills", "validate-evaluation"], cwd=working, env=env)
            charter = working / "charter.json"
            charter.write_text(
                json.dumps(
                    {
                        "objective": "Check the synthetic session fixture",
                        "charter": "Use only the local packaging smoke fixture.",
                        "scope": {
                            "environment": "Synthetic local fixture",
                            "narrative_resolution": "represented_by_structured_scope",
                            "targets": [
                                {
                                    "id": "form",
                                    "label": "Form",
                                    "components": ["form"],
                                    "operations": ["update"],
                                    "conditions": [],
                                }
                            ],
                        },
                        "context": {"summary": "A synthetic local form is available."},
                    }
                ),
                encoding="utf-8",
            )
            store = base / "persistent sessions Ω.sqlite3"
            created = run(
                [
                    str(cli),
                    "sessions",
                    "--store",
                    str(store),
                    "create",
                    "--file",
                    str(charter),
                    "--request-id",
                    "smoke-create",
                ],
                cwd=working,
                env=env,
            )
            session_id = json.loads(created.stdout)["session_id"]
            listed = run(
                [str(cli), "sessions", "--store", str(store), "list"],
                cwd=working,
                env=env,
            )
            assert json.loads(listed.stdout)[0]["id"] == session_id
            run(
                [
                    str(cli),
                    "sessions",
                    "--store",
                    str(store),
                    "report",
                    session_id,
                    "--detail",
                    "detailed",
                ],
                cwd=working,
                env=env,
            )
            skills_destination = base / "installed skills Ω"
            run(
                [
                    str(cli),
                    "skills",
                    "install",
                    "--client",
                    "codex",
                    "--destination",
                    str(skills_destination),
                ],
                cwd=working,
                env=env,
            )
            run(
                [
                    str(cli),
                    "skills",
                    "uninstall",
                    "--client",
                    "codex",
                    "--destination",
                    str(skills_destination),
                ],
                cwd=working,
                env=env,
            )
            (working / "mcp-smoke.py").write_text(MCP_SMOKE, encoding="utf-8")
            first_started = time.perf_counter()
            run(
                [str(python), str(working / "mcp-smoke.py"), str(cli)],
                cwd=working,
                env=env,
            )
            session_path = Path(env["BUGATLAS_SESSION_STORE"])
            if not session_path.is_file():
                raise SystemExit(
                    "MCP startup did not initialize the persistent session database"
                )
            first_startup = time.perf_counter() - first_started
            warm_started = time.perf_counter()
            run(
                [str(python), str(working / "mcp-smoke.py"), str(cli)],
                cwd=working,
                env=env,
            )
            warm_startup = time.perf_counter() - warm_started
            diagnostic_started = time.perf_counter()
            diagnostic = run(
                [str(cli), "doctor", "--format", "json"], cwd=working, env=env
            )
            if not json.loads(diagnostic.stdout)["ok"]:
                raise SystemExit(
                    f"doctor failed for {archive.name}: {diagnostic.stdout}"
                )
            diagnostic_seconds = time.perf_counter() - diagnostic_started
            package_dir = Path(
                os.fsdecode(
                    bytes.fromhex(
                        run(
                            [
                                str(python),
                                "-c",
                                "import os, bugatlas; from pathlib import Path; print(os.fsencode(Path(bugatlas.__file__).parent).hex())",
                            ],
                            cwd=working,
                            env=env,
                        ).stdout.strip()
                    )
                )
            )
            if os.name != "nt":
                original_modes = {
                    path: path.stat().st_mode & 0o777 for path in package_dir.rglob("*")
                }
                original_modes[package_dir] = package_dir.stat().st_mode & 0o777
                try:
                    for path in sorted(
                        original_modes, key=lambda item: len(item.parts), reverse=True
                    ):
                        path.chmod(original_modes[path] & ~0o222)
                    run([str(cli), "doctor"], cwd=working, env=env)
                    run([str(cli), "skills", "validate"], cwd=working, env=env)
                    readonly_skills = base / "read-only package skills"
                    run(
                        [
                            str(cli),
                            "skills",
                            "install",
                            "--client",
                            "codex",
                            "--destination",
                            str(readonly_skills),
                        ],
                        cwd=working,
                        env=env,
                    )
                finally:
                    for path, mode in sorted(
                        original_modes.items(),
                        key=lambda item: len(item[0].parts),
                    ):
                        path.chmod(mode)
            installed_size = sum(
                path.stat().st_size
                for path in package_dir.rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            )
            package_size = sum(
                path.stat().st_size for path in package_dir.rglob("*") if path.is_file()
            )
            print(
                f"{archive.name}: installed code/resources={installed_size:,} bytes; "
                f"installed after bytecode generation={package_size:,} bytes; "
                f"index build={index_seconds:.3f}s; first MCP startup={first_startup:.3f}s; "
                f"warm MCP startup={warm_startup:.3f}s; doctor={diagnostic_seconds:.3f}s"
            )
        uv = shutil.which("uv")
        uvx = shutil.which("uvx")
        if uv:
            wheel = next(path for path in archives if path.suffix == ".whl")
            source = next(path for path in archives if path.suffix == ".gz")
            for archive in (wheel, source):
                tool_home = base / f"uv tool home {archive.suffix} Ω"
                tool_bin = base / f"uv tool bin {archive.suffix} Ω"
                tool_env = os.environ.copy()
                tool_env.update(
                    {
                        "UV_CACHE_DIR": str(base / "uv cache Ω"),
                        "UV_TOOL_DIR": str(tool_home),
                        "UV_TOOL_BIN_DIR": str(tool_bin),
                        "BUGATLAS_CONFIG_DIR": str(base / "uv config Ω"),
                        "BUGATLAS_DATA_DIR": str(base / "uv data Ω"),
                        "BUGATLAS_CACHE_DIR": str(base / "uv cache paths Ω"),
                        "BUGATLAS_LOGS_DIR": str(base / "uv logs Ω"),
                    }
                )
                run(
                    [uv, "tool", "install", "--from", str(archive), "bugatlas"],
                    cwd=working,
                    env=tool_env,
                )
                cli = tool_bin / ("bugatlas.exe" if os.name == "nt" else "bugatlas")
                run(
                    [str(cli), "doctor", "--format", "json"],
                    cwd=working,
                    env=tool_env,
                )
                runner = [uvx] if uvx else [uv, "tool", "run"]
                run(
                    [*runner, "--from", str(archive), "bugatlas", "skills", "list"],
                    cwd=working,
                    env=tool_env,
                )
                print(f"uv tool install and uvx: passed for {archive.name}")
    return 0


MCP_SMOKE = """
import asyncio
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    async with stdio_client(StdioServerParameters(command=sys.argv[1], args=["mcp", "serve"], env=os.environ.copy())) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert "search_bug_patterns" in {tool.name for tool in tools.tools}
            response = await session.call_tool("search_bug_patterns", {"query": {"text": "concurrent update race"}})
            assert not response.isError

asyncio.run(main())
"""


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        reconfigure = getattr(sys.stderr, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="backslashreplace")
        print(str(error), file=sys.stderr)
        raise SystemExit(1) from None
