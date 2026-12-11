"""Exercise the real BugAtlas installation lifecycle on Linux or Windows.

Every scenario runs against a real bundle in an isolated home directory and
checks observable results (files, Codex configuration, Skills, sessions,
exit codes). Synthetic "next release" bundles are derived from the real one by
changing only the recorded source revision; they are labelled as such.

    python scripts/validate-installer-lifecycle.py --bundle out/bugatlas-...tar.gz \
        [--linux-installer out/bugatlas-install.sh] [--wheel dist/bugatlas-...whl] \
        [--legacy-installer old/install-bugatlas.py] [--report report.json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
import zipfile
from collections.abc import Callable
from pathlib import Path

WINDOWS = sys.platform == "win32"
ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_SESSION = ROOT / "examples" / "sessions" / "helpdesk.json"
UNRELATED = """model = "gpt-5"

[mcp_servers.playwright]
command = "npx"
args = ["@playwright/mcp@latest"]

[profiles.fast]
model = "o4-mini"
"""
RESULTS: list[dict[str, object]] = []


class Failed(AssertionError):
    pass


def check(condition: object, message: str) -> None:
    if not condition:
        raise Failed(message)


# ---------------------------------------------------------------------------
# Environment


class Home:
    """An isolated user profile with its own Codex config, Skills and data."""

    def __init__(self, base: Path, name: str) -> None:
        self.path = base / name
        self.path.mkdir(parents=True)
        self.codex = self.path / ".codex" / "config.toml"
        self.skills = self.path / ".agents" / "skills"
        self.codex.parent.mkdir()
        self.skills.mkdir(parents=True)
        (self.skills / "my-own-skill").mkdir()
        (self.skills / "my-own-skill" / "SKILL.md").write_text(
            "mine\n", encoding="utf-8"
        )
        self.codex.write_text(UNRELATED, encoding="utf-8")

    @property
    def root(self) -> Path:
        if WINDOWS:
            return self.path / "AppData" / "Local" / "Programs" / "BugAtlas"
        return self.path / ".local" / "lib" / "bugatlas"

    @property
    def launcher(self) -> Path:
        return self.root / "bin" / ("bugatlas.cmd" if WINDOWS else "bugatlas")

    def env(self, path: str | None = None) -> dict[str, str]:
        keep = (
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "PATHEXT",
            "TEMP",
            "TMP",
            "TMPDIR",
            "LANG",
            "LC_ALL",
            "SSL_CERT_FILE",
            "REQUESTS_CA_BUNDLE",
            "HTTPS_PROXY",
            "HTTP_PROXY",
            "NO_PROXY",
        )
        env = {key: os.environ[key] for key in keep if key in os.environ}
        env["PATH"] = path if path is not None else os.environ.get("PATH", "")
        env["HOME"] = str(self.path)
        if WINDOWS:
            env["USERPROFILE"] = str(self.path)
            env["LOCALAPPDATA"] = str(self.path / "AppData" / "Local")
            env["APPDATA"] = str(self.path / "AppData" / "Roaming")
        env["UV_TOOL_DIR"] = str(self.path / "uv-tools")
        env["UV_TOOL_BIN_DIR"] = str(self.path / ".local" / "bin")
        env["PYTHONUTF8"] = "1"
        return env

    def run(
        self,
        *command: str | Path,
        path: str | None = None,
        timeout: int = 900,
        check_ok: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        argv = [str(item) for item in command]
        if WINDOWS and argv[0].endswith(".cmd"):
            argv = ["cmd.exe", "/d", "/c", *argv]
        result = subprocess.run(
            argv,
            env=self.env(path),
            cwd=self.path,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            stdin=subprocess.DEVNULL,
        )
        if check_ok and result.returncode != 0:
            raise Failed(
                f"{argv[0]} {' '.join(argv[1:4])} failed ({result.returncode}):\n"
                f"{result.stdout[-3000:]}\n{result.stderr[-3000:]}"
            )
        return result

    def bugatlas(
        self, *args: str, **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        return self.run(self.launcher, *args, **kwargs)  # type: ignore[arg-type]

    def state(self) -> dict[str, object]:
        return json.loads((self.root / "installation.json").read_text(encoding="utf-8"))

    def codex_entry(self) -> dict[str, object] | None:
        data = tomllib.loads(self.codex.read_text(encoding="utf-8"))
        entry = data.get("mcp_servers", {}).get("bugatlas")
        return entry if isinstance(entry, dict) else None

    def unrelated_intact(self) -> None:
        data = tomllib.loads(self.codex.read_text(encoding="utf-8"))
        data.get("mcp_servers", {}).pop("bugatlas", None)
        check(data == tomllib.loads(UNRELATED), "unrelated Codex settings changed")
        check(
            (self.skills / "my-own-skill" / "SKILL.md").read_text(encoding="utf-8")
            == "mine\n",
            "unrelated Skill changed",
        )

    def create_session(self, python: str | Path, store: Path | None = None) -> str:
        args = (
            [python, "-I", "-m", "bugatlas", "sessions"]
            if python != "launcher"
            else [self.launcher, "sessions"]
        )
        if store is not None:
            args += ["--store", str(store)]
        result = self.run(
            *args,
            "create",
            "--file",
            EXAMPLE_SESSION,
            "--request-id",
            f"lifecycle-{time.time_ns()}",
        )
        return str(json.loads(result.stdout)["session_id"])

    def sessions(self, store: Path | None = None) -> list[str]:
        args = ["sessions"] + (["--store", str(store)] if store else []) + ["list"]
        return [item["id"] for item in json.loads(self.bugatlas(*args).stdout)]


# ---------------------------------------------------------------------------
# Bundles


def bundle_python(directory: Path) -> Path:
    runtime = directory / "bugatlas-bundle" / "runtime"
    return runtime / "python.exe" if WINDOWS else runtime / "bin" / "python3"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract(archive: Path, target: Path) -> Path:
    target.mkdir(parents=True)
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as stream:
            stream.extractall(target)
    else:
        with tarfile.open(archive) as stream:
            stream.extractall(target, filter="data")
    return target


def pack(directory: Path, archive: Path) -> None:
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(
            archive, "w", zipfile.ZIP_DEFLATED, compresslevel=1
        ) as stream:
            for path in sorted(directory.rglob("*")):
                stream.write(path, path.relative_to(directory))
    else:
        with tarfile.open(archive, "w:gz", compresslevel=1) as stream:
            stream.add(directory / "bugatlas-bundle", arcname="bugatlas-bundle")


def write_manifest(
    archive: Path, version: str, commit: str, digest: str | None = None
) -> None:
    (archive.parent / "bugatlas-release.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "version": version,
                "source_commit": commit,
                "artifacts": [
                    {
                        "name": archive.name,
                        "kind": "bundle",
                        "sha256": digest or sha256(archive),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


def derive(original: Path, work: Path, commit: str, *, broken: bool = False) -> Path:
    """Synthetic release: same code, another recorded revision (optionally broken)."""
    folder = work / f"derived-{commit[:8]}"
    extract(original, folder)
    bundle = folder / "bugatlas-bundle"
    metadata = json.loads((bundle / "bundle.json").read_text(encoding="utf-8"))
    metadata["source_commit"] = commit
    (bundle / "bundle.json").write_text(json.dumps(metadata), encoding="utf-8")
    build = next(bundle.joinpath("runtime").rglob("site-packages/bugatlas/_build.json"))
    data = json.loads(build.read_text(encoding="utf-8"))
    data["source_commit"] = commit
    build.write_text(json.dumps(data), encoding="utf-8")
    if broken:
        # A damaged catalog passes start-up but must fail staged verification.
        pattern = min(
            (build.parent / "resources" / "knowledge" / "patterns").rglob("*.yaml")
        )
        pattern.write_text("id: [broken\n", encoding="utf-8")
    output = work / f"release-{commit[:8]}"
    output.mkdir()
    archive = output / original.name
    pack(folder, archive)
    shutil.rmtree(folder)
    write_manifest(archive, metadata["version"], commit)
    return archive


# ---------------------------------------------------------------------------
# Scenario runner


def scenario(
    name: str, needs: Callable[[], bool] | None = None, reason: str = ""
) -> Callable[[Callable[[], dict[str, object] | None]], Callable[[], None]]:
    def decorate(
        function: Callable[[], dict[str, object] | None],
    ) -> Callable[[], None]:
        def runner() -> None:
            if needs is not None and not needs():
                RESULTS.append(
                    {"scenario": name, "result": "not run", "reason": reason}
                )
                print(f"[NOT RUN] {name}: {reason}", flush=True)
                return
            started = time.monotonic()
            try:
                extra = function() or {}
                RESULTS.append(
                    {
                        "scenario": name,
                        "result": "passed",
                        "seconds": round(time.monotonic() - started, 1),
                        **extra,
                    }
                )
                print(
                    f"[PASSED] {name} ({time.monotonic() - started:.1f} s) {extra or ''}",
                    flush=True,
                )
            except Exception as error:  # noqa: BLE001 - report every scenario
                RESULTS.append(
                    {"scenario": name, "result": "failed", "error": str(error)[-4000:]}
                )
                print(f"[FAILED] {name}: {error}", flush=True)

        return runner

    return decorate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--linux-installer", type=Path)
    parser.add_argument(
        "--wheel", type=Path, help="Wheel for the uv tool migration scenario"
    )
    parser.add_argument(
        "--legacy-installer", type=Path, help="Phase 09.7 install-bugatlas.py"
    )
    parser.add_argument("--setup-exe", type=Path, help="BugAtlas-Setup.exe (Windows)")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    for name in (
        "bundle",
        "linux_installer",
        "wheel",
        "legacy_installer",
        "setup_exe",
        "report",
    ):
        value = getattr(args, name)
        if value is not None:
            setattr(args, name, value.resolve())
    base = Path(tempfile.mkdtemp(prefix="bugatlas-lifecycle-"))
    release = base / "release"
    release.mkdir()
    bundle = release / args.bundle.name
    shutil.copy2(args.bundle, bundle)
    write_manifest(bundle, *json_identity(bundle))
    installer = None
    if args.linux_installer:
        installer = release / "bugatlas-install.sh"
        shutil.copy2(args.linux_installer, installer)
    v2 = derive(bundle, base, "2" * 40)
    v3 = derive(bundle, base, "3" * 40)
    broken = derive(bundle, base, "4" * 40, broken=True)
    counter = iter(range(1000))

    def home(label: str) -> Home:
        return Home(base, f"{label}-{next(counter)}")

    def install(
        h: Home, *extra: str, source: Path = bundle, check_ok: bool = True
    ) -> subprocess.CompletedProcess[str]:
        if installer is not None and source.name.endswith(".tar.gz"):
            return h.run(
                "sh", installer, "--bundle", source, "--yes", *extra, check_ok=check_ok
            )
        work = base / f"unpacked-{next(counter)}"
        extract(source, work)
        return h.run(
            bundle_python(work),
            "-I",
            "-m",
            "bugatlas",
            "install",
            "--bundle",
            source,
            "--yes",
            *extra,
            check_ok=check_ok,
        )

    shared: dict[str, Home] = {}

    @scenario("fresh install preserves unrelated configuration and Skills")
    def fresh() -> dict[str, object]:
        h = home("fresh")
        started = time.monotonic()
        install(h)
        seconds = round(time.monotonic() - started, 1)
        h.unrelated_intact()
        entry = h.codex_entry()
        state = h.state()
        check(entry and Path(str(entry["command"])).is_file(), "Codex command missing")
        check(
            entry and entry["args"] == ["-I", "-m", "bugatlas", "mcp", "serve"], "args"
        )
        check(
            str(state["slot"]) in str(entry and entry["command"]),
            "entry not on active slot",
        )
        identity = json.loads(h.bugatlas("version", "--format", "json").stdout)
        check(identity["source_commit"] == json_identity(bundle)[1], "wrong revision")
        for skill in ("bug-discovery", "exploratory-testing"):
            check(
                (h.skills / skill / ".bugatlas-managed.json").is_file(),
                f"{skill} missing",
            )
        doctor = h.bugatlas("doctor", "--format", "json")
        report = json.loads(doctor.stdout)
        check(report["mcp_server_health"] == "passed", "MCP probe did not pass")
        shared["main"] = h
        h.create_session("launcher")
        return {"install_seconds": seconds}

    @scenario("repeated installation is a health check, not a reinstall")
    def repeated() -> None:
        h = shared["main"]
        before = (
            h.codex.read_bytes(),
            sorted(p.name for p in (h.root / "slots").iterdir()),
        )
        result = install(h)
        check(
            "already installed" in result.stdout,
            "repeat install did not detect version",
        )
        after = (
            h.codex.read_bytes(),
            sorted(p.name for p in (h.root / "slots").iterdir()),
        )
        check(before == after, "repeat install changed files")

    @scenario("offline update keeps sessions, config and the previous version")
    def offline_update() -> dict[str, object]:
        h = shared["main"]
        sessions = h.sessions()
        old_slot = h.state()["slot"]
        started = time.monotonic()
        h.bugatlas("update", "--from", v2, "--yes")
        seconds = round(time.monotonic() - started, 1)
        state = h.state()
        check(state["source_commit"] == "2" * 40, "update did not activate v2")
        check(state["previous_slot"] == old_slot, "previous slot not retained")
        check((h.root / "slots" / str(old_slot)).is_dir(), "previous slot deleted")
        check(
            str(state["slot"]) in str(h.codex_entry()["command"]), "Codex not updated"
        )  # type: ignore[index]
        check(h.sessions() == sessions, "session history changed")
        h.unrelated_intact()
        return {"update_seconds": seconds}

    @scenario("invalid artifact integrity is refused before any change")
    def integrity() -> None:
        h = shared["main"]
        before = h.state()
        folder = base / "corrupt"
        folder.mkdir()
        corrupt = folder / v3.name
        data = bytearray(v3.read_bytes())
        data[len(data) // 2] ^= 0xFF
        corrupt.write_bytes(bytes(data))
        write_manifest(corrupt, before["version"], "3" * 40, sha256(v3))  # type: ignore[arg-type]
        result = h.bugatlas("update", "--from", corrupt, "--yes", check_ok=False)
        check(
            result.returncode != 0 and "Integrity check failed" in result.stderr,
            result.stderr,
        )
        check(h.state() == before, "state changed after integrity failure")
        if installer is not None:
            shell = h.run("sh", installer, "--bundle", corrupt, "--yes", check_ok=False)
            check(
                shell.returncode != 0 and "integrity check failed" in shell.stderr,
                shell.stderr,
            )

    @scenario("failed activation leaves the active version untouched")
    def failed_activation() -> None:
        h = shared["main"]
        before, config = h.state(), h.codex.read_bytes()
        result = h.bugatlas("update", "--from", broken, "--yes", check_ok=False)
        check(
            result.returncode != 0 and "failed verification" in result.stderr,
            result.stderr,
        )
        check(
            h.state() == before and h.codex.read_bytes() == config,
            "changed after failure",
        )
        check(not list(h.root.glob(".staging-*")), "staging directory left behind")
        h.bugatlas("doctor")

    @scenario("update while an MCP server runs from a version being replaced")
    def locked() -> dict[str, object]:
        h = shared["main"]
        entry = h.codex_entry()
        assert entry is not None
        running_slot = h.root / "slots" / str(h.state()["slot"])
        server = subprocess.Popen(
            [str(entry["command"]), *map(str, entry["args"])],  # type: ignore[call-overload]
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=h.env(),
        )
        try:
            time.sleep(3)
            check(server.poll() is None, "server did not start")
            h.bugatlas("update", "--from", v3, "--yes")
            check(h.state()["source_commit"] == "3" * 40, "update did not activate v3")
            # A second update makes the running version obsolete.
            result = h.bugatlas("update", "--from", bundle, "--yes")
            check(
                h.state()["source_commit"] == json_identity(bundle)[1],
                "update 2 failed",
            )
            check(server.poll() is None, "running server was terminated")
            kept = running_slot.exists()
            if WINDOWS:
                check(
                    kept and "still in use" in result.stdout,
                    "locked version not reported",
                )
        finally:
            server.terminate()
            server.wait(30)
        h.bugatlas("repair", "--yes")
        check(len(list((h.root / "slots").iterdir())) == 2, "old versions not pruned")
        return {"locked_version_kept_until_client_closed": kept}

    @scenario("rollback returns to the previous version and keeps sessions")
    def rollback() -> None:
        h = shared["main"]
        sessions = h.sessions()
        expected = h.state()["previous_version"]["source_commit"]  # type: ignore[index]
        h.bugatlas("update", "--rollback", "--yes")
        state = h.state()
        check(
            state["source_commit"] == expected,
            "rollback did not activate the previous version",
        )
        check(
            str(state["slot"]) in str(h.codex_entry()["command"]),
            "Codex not rolled back",
        )  # type: ignore[index]
        check(h.sessions() == sessions, "sessions changed by rollback")

    @scenario("rollback refuses a database the previous version cannot open")
    def schema_guard() -> None:
        h = home("schema")
        install(h)
        h.bugatlas("update", "--from", v2, "--yes")
        h.bugatlas("doctor")
        store = sessions_path(h)
        with sqlite3.connect(store) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            db.execute(f"PRAGMA user_version = {version + 50}")
        result = h.bugatlas("update", "--rollback", "--yes", check_ok=False)
        check(result.returncode != 0 and "cannot open" in result.stderr, result.stderr)
        check(h.state()["source_commit"] == "2" * 40, "rollback changed state")

    @scenario("interrupted update recovers and the old version keeps working")
    def interrupted() -> None:
        h = home("interrupt")
        install(h)
        before = h.state()
        argv = [str(h.launcher), "update", "--from", str(v2), "--yes"]
        if WINDOWS:
            argv = ["cmd.exe", "/d", "/c", *argv]
        process = subprocess.Popen(
            argv,
            env=h.env(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and not list(h.root.glob(".staging-*")):
            time.sleep(0.05)
        check(list(h.root.glob(".staging-*")), "staging never started")
        kill_tree(process)
        check(h.state() == before, "interrupted update changed the active version")
        h.bugatlas("version")
        repair = h.bugatlas("repair", "--yes")
        check("interrupted" in repair.stdout.lower(), repair.stdout)
        h.bugatlas("update", "--from", v2, "--yes")
        check(h.state()["source_commit"] == "2" * 40, "retry did not complete")

    @scenario("unavailable release channel is reported without changes")
    def channel() -> None:
        h = shared["main"]
        before = h.state()
        if WINDOWS:
            no_gh = str(Path(os.environ.get("SYSTEMROOT", "C:/Windows")) / "System32")
        else:
            tools = base / "tools-without-gh"
            tools.mkdir(exist_ok=True)
            for tool in ("sh", "cat"):
                link = tools / tool
                if not link.exists():
                    link.symlink_to(shutil.which(tool))  # type: ignore[arg-type]
            no_gh = str(tools)
        result = h.bugatlas("update", "--yes", path=no_gh, check_ok=False)
        check(result.returncode == 1 and "GitHub CLI" in result.stderr, result.stderr)
        fake = base / "fake-gh"
        fake.mkdir(exist_ok=True)
        if WINDOWS:
            (fake / "gh.cmd").write_text(
                "@echo error connecting to api.github.com 1>&2\r\n@exit /b 1\r\n"
            )
        else:
            (fake / "gh").write_text(
                "#!/bin/sh\necho 'error connecting to api.github.com' >&2\nexit 1\n"
            )
            (fake / "gh").chmod(0o755)
        result = h.bugatlas(
            "update",
            "--yes",
            path=str(fake) + os.pathsep + os.environ["PATH"],
            check_ok=False,
        )
        check(result.returncode == 1 and "unavailable" in result.stderr, result.stderr)
        check(h.state() == before, "state changed")

    @scenario("conflicting or invalid Codex configuration stops before changes")
    def conflicts() -> None:
        for label, text in (
            (
                "foreign",
                UNRELATED
                + '\n[mcp_servers.bugatlas]\ncommand = "node"\nargs = ["x.js"]\n',
            ),
            ("malformed", UNRELATED + "\n[mcp_servers.bugatlas\n"),
            (
                "inline",
                'mcp_servers = { bugatlas = { command = "bugatlas", args = ["mcp", "serve"] } }\n',
            ),
        ):
            h = home(label)
            h.codex.write_text(text, encoding="utf-8")
            result = install(h, check_ok=False)
            check(result.returncode != 0, f"{label}: install did not stop")
            check(
                h.codex.read_text(encoding="utf-8") == text, f"{label}: config changed"
            )
            check(
                not (h.root / "installation.json").exists(),
                f"{label}: installed anyway",
            )
        h = home("codex-no")
        h.codex.write_text(
            UNRELATED + '\n[mcp_servers.bugatlas]\ncommand = "node"\n', encoding="utf-8"
        )
        install(h, "--codex", "no")
        check(h.codex_entry() == {"command": "node"}, "--codex no changed the entry")

    @scenario(
        "missing prerequisite is reported",
        lambda: installer is not None and not WINDOWS,
        "Linux shell installer only",
    )
    def prerequisite() -> None:
        h = home("prereq")
        tools = base / "tools-without-tar"
        tools.mkdir()
        for tool in (
            "sh",
            "uname",
            "id",
            "mktemp",
            "gzip",
            "sha256sum",
            "cut",
            "dirname",
            "rm",
            "sed",
            "grep",
            "ldd",
            "mkdir",
            "basename",
            "printf",
        ):
            found = shutil.which(tool)
            if found:
                (tools / tool).symlink_to(found)
        result = h.run(
            "sh",
            installer,
            "--bundle",
            bundle,
            "--yes",
            path=str(tools),
            check_ok=False,
        )  # type: ignore[arg-type]
        check(
            result.returncode != 0 and "missing prerequisite 'tar'" in result.stderr,
            result.stderr,
        )

    @scenario(
        "insufficient permissions stop before changes",
        lambda: not WINDOWS and os.geteuid() != 0,
        "needs a non-root Linux user",
    )
    def permissions() -> None:
        h = home("perm")
        parent = h.root.parent
        parent.mkdir(parents=True)
        parent.chmod(0o555)
        try:
            result = install(h, check_ok=False)
            check(
                result.returncode != 0
                and "permission" in (result.stderr + result.stdout).lower(),
                result.stderr,
            )
            check(h.codex.read_text(encoding="utf-8") == UNRELATED, "config changed")
        finally:
            parent.chmod(0o755)

    @scenario(
        "migration from a manual uv tool installation",
        lambda: args.wheel is not None and shutil.which("uv") is not None,
        "needs uv and a wheel",
    )
    def migrate_uv() -> None:
        h = home("uvtool")
        h.run("uv", "tool", "install", "--from", args.wheel, "bugatlas")  # type: ignore[arg-type]
        tool = h.path / ".local" / "bin" / ("bugatlas.exe" if WINDOWS else "bugatlas")
        check(tool.exists(), "uv tool shim missing")
        store = h.path / "custom-data" / "sessions.sqlite3"
        store.parent.mkdir()
        session = h.create_session(tool_python(h), store)
        h.codex.write_text(
            UNRELATED + "\n[mcp_servers.bugatlas]\n"
            f'command = {json.dumps(tool.as_posix())}\nargs = ["mcp", "serve"]\n'
            "startup_timeout_sec = 40\n\n[mcp_servers.bugatlas.env]\n"
            f"BUGATLAS_SESSION_STORE = {json.dumps(store.as_posix())}\n",
            encoding="utf-8",
        )
        h.run(tool, "skills", "install", "--client", "codex")
        result = install(h)
        check("uv tool installation" in result.stdout, "uv tool not detected")
        entry = h.codex_entry()
        assert entry is not None
        check(
            entry["env"] == {"BUGATLAS_SESSION_STORE": store.as_posix()},
            "env override lost",
        )
        check(entry["startup_timeout_sec"] == 40, "custom setting lost")
        check(not (h.path / "uv-tools" / "bugatlas").exists(), "uv tool not removed")
        check(session in h.sessions(store), "session history lost")
        check(store.is_file(), "custom session store moved")
        h.unrelated_intact()

    @scenario("migration from a source-checkout configuration with legacy Skills")
    def migrate_checkout() -> None:
        h = home("checkout")
        checkout = h.path / "src" / "BugAtlas"
        checkout.mkdir(parents=True)
        (checkout / "marker.txt").write_text("checkout", encoding="utf-8")
        h.codex.write_text(
            UNRELATED + '\n[mcp_servers.bugatlas]\ncommand = "uv"\n'
            f'args = ["--directory", {json.dumps(checkout.as_posix())}, "run", "bugatlas", "mcp", "serve"]\n',
            encoding="utf-8",
        )
        legacy = extract(bundle, base / f"legacy-skills-{next(counter)}")
        source = next(legacy.rglob("site-packages/bugatlas/resources/skills"))
        for skill in source.iterdir():
            shutil.copytree(skill, h.skills / skill.name)
        result = install(h)
        check(
            "source checkout" in result.stdout and "backed up" in result.stdout,
            result.stdout,
        )
        check((checkout / "marker.txt").is_file(), "checkout touched")
        check(h.codex_entry()["command"] != "uv", "entry not migrated")  # type: ignore[index]
        check(
            any(h.skills.parent.glob("skills.bugatlas-backups/*/bug-discovery")),
            "legacy Skills not backed up",
        )
        h.unrelated_intact()

    @scenario(
        "migration from the Phase 09.7 guided installation",
        lambda: args.legacy_installer is not None and args.wheel is not None,
        "needs the Phase 09.7 installer script and a wheel",
    )
    def migrate_097() -> None:
        h = home("legacy097")
        h.run(
            sys.executable,
            args.legacy_installer,
            "install",
            "--wheel",
            args.wheel,  # type: ignore[arg-type]
            "--sha256",
            sha256(args.wheel),
            "--configure-codex",
            "--yes",
        )  # type: ignore[arg-type]
        old = h.path / ".bugatlas" / "installation"
        check((old / "installation.json").is_file(), "legacy installer did not install")
        result = install(h)
        check("previous guided installation" in result.stdout, result.stdout)
        check(not (old / "installation.json").exists(), "legacy package not removed")
        check(any((old / "backups").iterdir()), "legacy backups removed")
        text = h.codex.read_text(encoding="utf-8")
        check(text.count("# BEGIN BugAtlas installer") == 1, "duplicate managed blocks")
        h.unrelated_intact()

    @scenario("uninstall preserves sessions and unrelated files; repeat is a no-op")
    def uninstall() -> None:
        h = shared["main"]
        sessions = h.sessions()
        store = sessions_path(h)
        launcher = h.launcher
        h.run(launcher, "uninstall", "--yes")
        check(h.codex_entry() is None, "Codex entry not removed")
        check(not (h.skills / "bug-discovery").exists(), "managed Skill not removed")
        h.unrelated_intact()
        check(store.is_file(), "session database removed")
        check(not (h.root / "slots").exists(), "program files remain")
        with sqlite3.connect(store) as db:
            count = db.execute("SELECT count(*) FROM sessions").fetchone()[0]
        check(count == len(sessions), "session rows changed")
        work = base / "reinstall-tools"
        extract(bundle, work)
        again = h.run(bundle_python(work), "-I", "-m", "bugatlas", "uninstall", "--yes")
        check("nothing to remove" in again.stdout, again.stdout)

    @scenario(
        "Windows Setup.exe: silent install, repeat, and uninstall",
        lambda: WINDOWS and args.setup_exe is not None,
        "Windows with BugAtlas-Setup.exe",
    )
    def setup_exe() -> dict[str, object]:
        h = home("setup")
        local = Path(os.environ["LOCALAPPDATA"])
        root = local / "Programs" / "BugAtlas"
        env = {**h.env(), "LOCALAPPDATA": str(local)}
        log = base / "setup.log"

        def setup() -> float:
            started = time.monotonic()
            subprocess.run(
                [
                    str(args.setup_exe),
                    "/VERYSILENT",
                    "/SUPPRESSMSGBOXES",
                    "/BUGATLASYES=1",
                    f"/LOG={log}",
                ],
                env=env,
                check=True,
                timeout=900,
            )
            return round(time.monotonic() - started, 1)

        seconds = setup()
        state = json.loads((root / "installation.json").read_text(encoding="utf-8"))
        entry = h.codex_entry()
        check(
            entry is not None and str(state["slot"]) in str(entry["command"]),
            "Setup did not configure Codex",
        )
        launcher = root / "bin" / "bugatlas.cmd"
        doctor = subprocess.run(
            ["cmd.exe", "/d", "/c", str(launcher), "doctor", "--format", "json"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        check(
            json.loads(doctor.stdout)["mcp_server_health"] == "passed",
            doctor.stdout[-2000:],
        )
        h.unrelated_intact()
        repeat = setup()
        check(
            json.loads((root / "installation.json").read_text(encoding="utf-8"))
            == state,
            "repeat Setup changed the installation",
        )
        subprocess.run(
            [str(root / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES"],
            env=env,
            check=True,
            timeout=600,
        )
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and (root / "unins000.exe").exists():
            time.sleep(1)
        check(
            not (root / "installation.json").exists(),
            "uninstaller left the installation",
        )
        check(not (root / "slots").exists(), "uninstaller left program files")
        check(h.codex_entry() is None, "uninstaller left the Codex entry")
        h.unrelated_intact()
        return {"setup_seconds": seconds, "repeat_setup_seconds": repeat}

    for step in (
        setup_exe,
        fresh,
        repeated,
        offline_update,
        integrity,
        failed_activation,
        locked,
        rollback,
        schema_guard,
        interrupted,
        channel,
        conflicts,
        prerequisite,
        permissions,
        migrate_uv,
        migrate_checkout,
        migrate_097,
        uninstall,
    ):
        step()
    report = {
        "platform": sys.platform,
        "bundle": args.bundle.name,
        "bundle_size": args.bundle.stat().st_size,
        "results": RESULTS,
    }
    if args.report:
        args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    shutil.rmtree(base, ignore_errors=True)
    failed = [item for item in RESULTS if item["result"] == "failed"]
    print(
        f"{len(RESULTS) - len(failed)} of {len(RESULTS)} scenarios passed or were not applicable;"
        f" {len(failed)} failed."
    )
    return 1 if failed else 0


def json_identity(archive: Path) -> tuple[str, str]:
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as stream:
            data = json.loads(stream.read("bugatlas-bundle/bundle.json"))
    else:
        with tarfile.open(archive) as stream:
            member = stream.extractfile("bugatlas-bundle/bundle.json")
            assert member is not None
            data = json.load(member)
    return str(data["version"]), str(data["source_commit"])


def sessions_path(h: Home) -> Path:
    if WINDOWS:
        return h.path / "AppData" / "Local" / "BugAtlas" / "sessions.sqlite3"
    return h.path / ".local" / "share" / "bugatlas" / "sessions.sqlite3"


def tool_python(h: Home) -> Path:
    tool = h.path / "uv-tools" / "bugatlas"
    return tool / "Scripts" / "python.exe" if WINDOWS else tool / "bin" / "python"


def kill_tree(process: subprocess.Popen[bytes]) -> None:
    if WINDOWS:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
    else:
        process.kill()
    process.wait(30)


if __name__ == "__main__":
    raise SystemExit(main())
