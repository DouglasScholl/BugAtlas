"""Platform helpers: locations, process checks, launchers and the Windows user PATH."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WINDOWS = sys.platform == "win32"
LAUNCHER_MARK = "BugAtlas managed launcher"


def default_root() -> Path:
    override = os.environ.get("BUGATLAS_INSTALL_ROOT")
    if override:
        return Path(override).expanduser()
    if WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Programs" / "BugAtlas"
    return Path.home() / ".local" / "lib" / "bugatlas"


def codex_config_path() -> Path:
    home = os.environ.get("CODEX_HOME")
    return (Path(home) if home else Path.home() / ".codex") / "config.toml"


def codex_detected() -> bool:
    return codex_config_path().parent.is_dir() or shutil.which("codex") is not None


def default_skills_dir() -> Path:
    return Path.home() / ".agents" / "skills"


def user_bin() -> Path:
    return Path.home() / ".local" / "bin"


def slot_python(slot: Path) -> Path:
    return slot / "python.exe" if WINDOWS else slot / "bin" / "python3"


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    temporary = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists():
            shutil.copymode(path, temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if WINDOWS:
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined,unused-ignore]
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return bool(kernel32.GetLastError() == 5)  # access denied: it exists
        code = ctypes.c_ulong()
        try:
            kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        finally:
            kernel32.CloseHandle(handle)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def run_json(
    command: list[str], env: dict[str, str] | None = None, timeout: int = 60
) -> object:
    result = subprocess.run(
        command, capture_output=True, text=True, env=env, timeout=timeout, check=False
    )
    if result.returncode != 0:
        lines = (result.stderr or result.stdout).strip().splitlines()
        raise RuntimeError(lines[-1] if lines else f"exit status {result.returncode}")
    try:
        return json.loads(result.stdout)
    except ValueError:
        raise RuntimeError("unexpected output from the BugAtlas runtime") from None


def launcher_path(root: Path) -> Path:
    return root / "bin" / ("bugatlas.cmd" if WINDOWS else "bugatlas")


def launcher_text(root: Path) -> str:
    if WINDOWS:
        return (
            "@echo off\r\n"
            f"rem {LAUNCHER_MARK}\r\n"
            "setlocal\r\n"
            'set "BUGATLAS_HOME=%~dp0.."\r\n'
            'set /p BUGATLAS_SLOT=<"%BUGATLAS_HOME%\\active"\r\n'
            '"%BUGATLAS_HOME%\\slots\\%BUGATLAS_SLOT%\\python.exe" -I -m bugatlas %*\r\n'
            "exit /b %ERRORLEVEL%\r\n"
        )
    quoted = shlex.quote(str(root))
    return (
        "#!/bin/sh\n"
        f"# {LAUNCHER_MARK}\n"
        f"root={quoted}\n"
        'slot=$(cat "$root/active" 2>/dev/null) || {\n'
        '  echo "BugAtlas installation is incomplete. Run: bugatlas-install.sh" >&2\n'
        "  exit 1\n"
        "}\n"
        'exec "$root/slots/$slot/bin/python3" -I -m bugatlas "$@"\n'
    )


def is_our_link(link: Path, root: Path) -> bool:
    if not link.is_symlink():
        return False
    try:
        return Path(os.readlink(link)) == launcher_path(root)
    except OSError:
        return False


def windows_user_path() -> list[str]:
    if sys.platform != "win32":
        raise OSError("the Windows user PATH exists only on Windows")
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
        try:
            value, _ = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            return []
    return [item for item in str(value).split(";") if item]


def set_windows_user_path(entries: list[str]) -> None:
    if sys.platform != "win32":
        raise OSError("the Windows user PATH exists only on Windows")
    import ctypes
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, ";".join(entries))
    result = ctypes.c_ulong()
    ctypes.windll.user32.SendMessageTimeoutW(
        0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, ctypes.byref(result)
    )


def slot_in_use(slot: Path) -> bool:
    """Whether a running process executes from ``slot`` (best effort)."""
    if WINDOWS:
        # A directory holding a running executable cannot be renamed on Windows.
        probe = slot.with_name(f".probe-{slot.name}")
        try:
            os.rename(slot, probe)
        except OSError:
            return True
        os.rename(probe, slot)
        return False
    resolved = slot.resolve()
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            if Path(os.readlink(entry / "exe")).is_relative_to(resolved):
                return True
        except OSError:
            continue
    return False


def same_path(left: str | Path, right: str | Path) -> bool:
    return os.path.normcase(os.path.normpath(str(left))) == os.path.normcase(
        os.path.normpath(str(right))
    )
