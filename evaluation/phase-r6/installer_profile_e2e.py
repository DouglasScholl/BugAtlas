"""End-to-end check of the coordinated installer gate with the REAL installer and host.

Uses a real installer bundle and, when available, the real Codex host (`codex app-server`).
Everything lives in a temporary home: its own install root, Codex config, Skills directory and
data. The Windows user PATH (a global registry value) is never written: the install step runs
through a wrapper that replaces only the two PATH functions of the installer.

    python installer_profile_e2e.py --bundle <bundle.zip|tar.gz> [--codex <codex>] --report out.json

Scenarios (each a named check in the report):
  1. fresh install with ``--tool-profile routine``: server args and Skills together
  2. the real host discovers the installer-written config and Skills (routine-2)
  3. rollback ``profile set legacy``: six Skills, no profile argument, host sees legacy-1
  4. switch of an installed legacy suite to routine keeps a locally edited Skill
  5. unrelated Codex settings and Skills survive every step byte for byte
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import tomllib
import zipfile
from pathlib import Path
from typing import Any

WINDOWS = sys.platform == "win32"
UNRELATED = (
    'model = "fictional"\n\n[mcp_servers.other]\ncommand = "npx"\nargs = ["x"]\n'
)
CHECKS: list[dict[str, Any]] = []


def check(name: str, ok: bool, detail: object = None) -> None:
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(
        ("PASS " if ok else "FAIL ") + name + ("" if ok else f" :: {detail}"),
        flush=True,
    )


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Home:
    def __init__(self, base: Path, bundle: Path) -> None:
        self.path = base / "home"
        self.project = self.path / "project"
        self.codex_home = self.path / ".codex"
        self.config = self.codex_home / "config.toml"
        self.skills = self.project / ".agents" / "skills"
        for directory in (self.codex_home, self.skills, self.project / ".git"):
            directory.mkdir(parents=True)
        self.config.write_bytes(UNRELATED.encode())
        (self.skills / "my-own-skill").mkdir()
        (self.skills / "my-own-skill" / "SKILL.md").write_text(
            "mine\n", encoding="utf-8"
        )
        self.root = (
            self.path / "AppData" / "Local" / "Programs" / "BugAtlas"
            if WINDOWS
            else self.path / ".local" / "lib" / "bugatlas"
        )
        self.bundle = bundle
        unpacked = base / "unpacked"
        unpacked.mkdir()
        if bundle.name.endswith(".zip"):
            with zipfile.ZipFile(bundle) as archive:
                archive.extractall(unpacked)
        else:
            with tarfile.open(bundle) as archive:
                archive.extractall(unpacked, filter="data")
        runtime = unpacked / "bugatlas-bundle" / "runtime"
        self.python = runtime / ("python.exe" if WINDOWS else "bin/python3")
        data = json.loads(
            (unpacked / "bugatlas-bundle" / "bundle.json").read_text("utf-8")
        )
        self.commit = str(data["source_commit"])
        self.digest = sha(bundle)

    def env(self) -> dict[str, str]:
        keep = (
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "PATHEXT",
            "TEMP",
            "TMP",
            "TMPDIR",
            "LANG",
        )
        env = {k: os.environ[k] for k in keep if k in os.environ}
        env["PATH"] = os.environ.get("PATH", "")
        env["HOME"] = str(self.path)
        env["CODEX_HOME"] = str(self.codex_home)
        env["PYTHONUTF8"] = "1"
        if WINDOWS:
            env["USERPROFILE"] = str(self.path)
            env["LOCALAPPDATA"] = str(self.path / "AppData" / "Local")
            env["APPDATA"] = str(self.path / "AppData" / "Roaming")
        return env

    def run(
        self, argv: list[str | Path], timeout: int = 900
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(a) for a in argv],
            env=self.env(),
            cwd=self.path,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            stdin=subprocess.DEVNULL,
        )

    def install(self, *extra: str) -> subprocess.CompletedProcess[str]:
        # PATH registry writes are replaced so the user's global environment is untouched.
        code = (
            "import sys\n"
            "from bugatlas.installation import system\n"
            "system.windows_user_path = lambda: ['x']\n"
            "system.set_windows_user_path = lambda entries: None\n"
            "from bugatlas.cli import main\n"
            "sys.exit(main(sys.argv[1:]))\n"
        )
        return self.run(
            [
                self.python,
                "-I",
                "-c",
                code,
                "install",
                "--bundle",
                self.bundle,
                "--bundle-sha256",
                self.digest,
                "--yes",
                "--codex",
                "yes",
                "--skills-dir",
                self.skills,
                *extra,
            ]
        )

    @property
    def launcher(self) -> list[str | Path]:
        launcher = self.root / "bin" / ("bugatlas.cmd" if WINDOWS else "bugatlas")
        return ["cmd.exe", "/d", "/c", launcher] if WINDOWS else [launcher]

    def bugatlas(self, *args: str) -> subprocess.CompletedProcess[str]:
        return self.run([*self.launcher, *args])

    def entry(self) -> dict[str, Any]:
        entry = tomllib.loads(self.config.read_text("utf-8"))["mcp_servers"]["bugatlas"]
        return dict(entry)

    def state(self) -> dict[str, Any]:
        return dict(json.loads((self.root / "installation.json").read_text("utf-8")))

    def skill_names(self) -> set[str]:
        return {p.name for p in self.skills.iterdir() if p.is_dir()} - {"my-own-skill"}

    def unrelated_intact(self) -> bool:
        data = tomllib.loads(self.config.read_text("utf-8"))
        data.get("mcp_servers", {}).pop("bugatlas", None)
        mine = (self.skills / "my-own-skill" / "SKILL.md").read_text(
            "utf-8"
        ) == "mine\n"
        return data == tomllib.loads(UNRELATED) and mine


def host_view(codex: str, home: Home) -> dict[str, Any]:
    """Ask the real Codex host which Skills and tools it loads from this installation."""
    process = subprocess.Popen(
        [codex, "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=home.env(),
        cwd=home.project,
        text=True,
        encoding="utf-8",
    )
    lines: queue.Queue[str] = queue.Queue()

    def pump() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            lines.put(line)

    threading.Thread(target=pump, daemon=True).start()

    def rpc(ident: int, method: str, params: dict[str, Any]) -> dict[str, Any]:
        assert process.stdin is not None
        process.stdin.write(
            json.dumps(
                {"jsonrpc": "2.0", "id": ident, "method": method, "params": params}
            )
            + "\n"
        )
        process.stdin.flush()
        end = time.time() + 120
        while time.time() < end:
            try:
                message = json.loads(lines.get(timeout=1))
            except (queue.Empty, ValueError):
                continue
            if message.get("id") == ident:
                return dict(message)
        return {}

    try:
        rpc(1, "initialize", {"clientInfo": {"name": "r6-e2e", "version": "0"}})
        assert process.stdin is not None
        process.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": "initialized"}) + "\n"
        )
        process.stdin.flush()
        skills = rpc(
            2, "skills/list", {"cwds": [str(home.project)], "forceReload": True}
        )
        servers = rpc(3, "mcpServerStatus/list", {"detail": "toolsAndAuthOnly"})
        thread = rpc(4, "thread/start", {"cwd": str(home.project)})
        thread_id = ((thread.get("result") or {}).get("thread") or {}).get("id")
        catalog: dict[str, Any] = {}
        if thread_id:
            called = rpc(
                5,
                "mcpServer/tool/call",
                {
                    "server": "bugatlas",
                    "threadId": thread_id,
                    "tool": "get_catalog_info",
                    "arguments": {},
                },
            )
            structured = (called.get("result") or {}).get("structuredContent") or {}
            catalog = {
                k: structured.get(k)
                for k in ("source_revision", "tool_profile", "contract")
            }
    finally:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
    repo = sorted(
        s["name"]
        for entry in (skills.get("result") or {}).get("data", [])
        for s in entry.get("skills", [])
        if s["scope"] == "repo"
    )
    tools = sorted(
        t
        for server in (servers.get("result") or {}).get("data", [])
        if server.get("name") == "bugatlas"
        for t in server.get("tools", {})
    )
    return {"repo_skills": repo, "tools": tools, "catalog": catalog}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--codex")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    legacy_names = {
        "bug-discovery",
        "bug-investigation",
        "bug-reporting",
        "context-analysis",
        "edge-case-analysis",
        "exploratory-testing",
    }
    routine_names = {"qa-exploration", "bugatlas-routine"}
    base = Path(tempfile.mkdtemp(prefix="bugatlas-r6-e2e-"))
    try:
        home = Home(base, args.bundle.resolve())
        # 1. fresh install straight into the routine profile
        done = home.install("--tool-profile", "routine")
        check(
            "install/routine-exit-0",
            done.returncode == 0,
            (done.stdout + done.stderr)[-1500:],
        )
        if done.returncode != 0:
            return finish(args)
        entry = home.entry()
        check(
            "install/codex-args-carry-routine",
            entry["args"][-2:] == ["--tool-profile", "routine"],
            entry["args"],
        )
        check(
            "install/skills-are-the-routine-pair",
            home.skill_names() == routine_names,
            sorted(home.skill_names()),
        )
        check(
            "install/state-records-profile",
            home.state().get("tool_profile") == "routine",
            home.state().get("tool_profile"),
        )
        check("install/unrelated-intact", home.unrelated_intact())
        doctor = home.bugatlas("doctor", "--format", "json")
        report = (
            json.loads(doctor.stdout) if doctor.stdout.strip().startswith("{") else {}
        )
        check(
            "install/doctor-mcp-probe-passes",
            report.get("mcp_server_health") == "passed",
            report.get("mcp_server_health"),
        )
        # 2. the real host
        if args.codex:
            seen = host_view(args.codex, home)
            check(
                "host/routine-skills-discovered",
                seen["repo_skills"] == sorted(routine_names),
                seen["repo_skills"],
            )
            check("host/five-routine-tools", len(seen["tools"]) == 5, seen["tools"])
            check(
                "host/catalog-reports-routine-2-and-revision",
                seen["catalog"].get("tool_profile") == "routine"
                and seen["catalog"].get("contract") == "routine-2"
                and seen["catalog"].get("source_revision") == home.commit,
                seen["catalog"],
            )
        # 3. rollback to legacy
        done = home.bugatlas("profile", "set", "legacy", "--yes")
        check(
            "rollback/profile-set-legacy-exit-0",
            done.returncode == 0,
            (done.stdout + done.stderr)[-1500:],
        )
        entry = home.entry()
        check(
            "rollback/profile-argument-removed",
            "--tool-profile" not in entry["args"],
            entry["args"],
        )
        check(
            "rollback/six-legacy-skills",
            home.skill_names() == legacy_names,
            sorted(home.skill_names()),
        )
        check("rollback/unrelated-intact", home.unrelated_intact())
        if args.codex:
            seen = host_view(args.codex, home)
            check(
                "host/legacy-pair-after-rollback",
                seen["repo_skills"] == sorted(legacy_names)
                and seen["catalog"].get("tool_profile") == "legacy"
                and len(seen["tools"]) == 26,
                [seen["repo_skills"], seen["catalog"], len(seen["tools"])],
            )
        # 4. migration of an installed legacy suite with a locally edited Skill
        mine = home.skills / "bug-discovery" / "SKILL.md"
        mine.write_text(mine.read_text("utf-8") + "\nlocal note\n", encoding="utf-8")
        done = home.bugatlas("profile", "set", "routine", "--yes")
        check(
            "migration/switch-keeps-edited-skill",
            done.returncode == 0
            and "local note" in mine.read_text("utf-8")
            and routine_names <= home.skill_names(),
            (done.stdout + done.stderr)[-800:],
        )
        check("migration/unrelated-intact", home.unrelated_intact())
        show = home.bugatlas("profile", "show")
        check("migration/profile-show", "routine" in show.stdout, show.stdout)
        backups = home.skills.with_name(home.skills.name + ".bugatlas-backups")
        check(
            "migration/legacy-skills-backed-up",
            backups.is_dir() and any(backups.iterdir()),
        )
        # 5. refusal leaves everything unchanged (unknown profile is rejected by the parser)
        before = (
            home.config.read_bytes(),
            (home.root / "installation.json").read_bytes(),
        )
        bad = home.bugatlas("profile", "set", "nonsense", "--yes")
        check(
            "refusal/unknown-profile-changes-nothing",
            bad.returncode != 0
            and before
            == (
                home.config.read_bytes(),
                (home.root / "installation.json").read_bytes(),
            ),
        )
        return finish(args)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def finish(args: argparse.Namespace) -> int:
    failed = [c["check"] for c in CHECKS if not c["ok"]]
    if args.report:
        text = json.dumps(
            {"platform": sys.platform, "checks": CHECKS, "failed": failed},
            indent=2,
            ensure_ascii=False,
        )
        args.report.write_text(
            text.replace(tempfile.gettempdir(), "<temp>"), encoding="utf-8"
        )
    print(f"{len(CHECKS) - len(failed)}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
