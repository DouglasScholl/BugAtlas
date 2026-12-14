"""Identify Python sources at the loaded module, never the caller's working tree."""

import base64
import csv
import io
import hashlib
import re
import subprocess
from importlib import metadata
from pathlib import Path

from .paths import installed_source_revision


def _checkout(package: Path) -> str:
    root = package.parent.parent
    if package.parent.name != "src" or not (root / ".git").exists():
        return "unknown"
    # Read committed blob IDs without running checkout filters or looking at cwd.
    tree = subprocess.check_output(
        [
            "git",
            "--git-dir",
            str((root / ".git").resolve()),
            "ls-tree",
            "-r",
            "-z",
            "HEAD",
            "--",
            "src/bugatlas",
        ],
        cwd=root,
        stderr=subprocess.DEVNULL,
        timeout=3,
    )
    expected = {}
    for record in tree.split(b"\0"):
        if record.endswith(b".py"):
            attrs, path = record.split(b"\t", 1)
            expected[path.decode()] = attrs.split()[-1].decode()
    if "src/bugatlas/provenance.py" not in expected:
        return "unknown"
    if set(expected) != {p.relative_to(root).as_posix() for p in package.rglob("*.py")}:
        return "modified"
    for name, oid in expected.items():
        content = (root / name).read_bytes()
        digest = hashlib.new(
            "sha1" if len(oid) == 40 else "sha256", usedforsecurity=False
        )
        digest.update(f"blob {len(content)}\0".encode() + content)
        if digest.hexdigest() != oid:
            return "modified"
    return "editable"


def package_source() -> tuple[str, str | None]:
    """Only a matching installed wheel with intact recorded Python files yields a SHA."""
    package = Path(__file__).resolve().parent
    try:
        dist = metadata.distribution("bugatlas")
        if package != Path(str(dist.locate_file("bugatlas"))).resolve():
            return _checkout(package), None
        revision = installed_source_revision()
        if not revision or not re.fullmatch("[0-9a-f]{40}", revision):
            return "unknown", None
        # Distribution.files can filter missing files before comparison.
        recorded = {}
        for name, checksum, _size in csv.reader(
            io.StringIO(dist.read_text("RECORD") or ""), strict=True
        ):
            if name.startswith("bugatlas/") and (
                name.endswith(".py") or name == "bugatlas/_build.json"
            ):
                if name in recorded or not checksum.startswith("sha256="):
                    return "unknown", None
                recorded[name] = checksum.removeprefix("sha256=")
        if (
            "bugatlas/_build.json" not in recorded
            or "bugatlas/provenance.py" not in recorded
        ):
            return "unknown", None
        actual = {
            "bugatlas/_build.json",
            *(p.relative_to(package.parent).as_posix() for p in package.rglob("*.py")),
        }
        if actual != set(recorded):
            return "modified", None
        for name, checksum in recorded.items():
            digest = hashlib.sha256((package.parent / name).read_bytes()).digest()
            if base64.urlsafe_b64encode(digest).rstrip(b"=").decode() != checksum:
                return "modified", None
        return "packaged", revision
    except (
        OSError,
        csv.Error,
        ValueError,
        metadata.PackageNotFoundError,
        subprocess.SubprocessError,
    ):
        return "unknown", None
