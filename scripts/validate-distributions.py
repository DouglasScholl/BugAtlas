"""Check archive integrity and report distribution sizes."""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import tarfile
import zipfile
from pathlib import Path


def validate_wheel(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError(f"{path}: corrupt ZIP member")
        names = set(archive.namelist())
        package_files = [
            name for name in names if name.startswith("bugatlas/resources/")
        ]
        if not any(
            name.endswith("/taxonomy/vocabulary.yaml") for name in package_files
        ):
            raise ValueError(f"{path}: missing knowledge catalog")
        if not any(name.endswith("/bug-report.schema.json") for name in package_files):
            raise ValueError(f"{path}: missing skill supporting assets")
        if any(name.endswith((".sqlite", ".sqlite3", ".db")) for name in names):
            raise ValueError(f"{path}: generated database included")
        record_name = next(name for name in names if name.endswith(".dist-info/RECORD"))
        records = csv.reader(io.StringIO(archive.read(record_name).decode("utf-8")))
        for name, checksum, size in records:
            if name == record_name:
                continue
            content = archive.read(name)
            if size and len(content) != int(size):
                raise ValueError(f"{path}: wrong size in RECORD for {name}")
            if checksum:
                algorithm, expected = checksum.split("=", maxsplit=1)
                actual = (
                    base64.urlsafe_b64encode(hashlib.new(algorithm, content).digest())
                    .rstrip(b"=")
                    .decode()
                )
                if actual != expected:
                    raise ValueError(f"{path}: wrong hash in RECORD for {name}")


def validate_sdist(path: Path) -> None:
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getnames()
        if not members or any(".git/" in name or "/.venv" in name for name in members):
            raise ValueError(f"{path}: invalid source distribution contents")
        if not any(
            name.endswith("/resources/knowledge/taxonomy/vocabulary.yaml")
            for name in members
        ):
            raise ValueError(f"{path}: missing bundled catalog source")
        if not any(
            name.endswith("/resources/skills/bug-reporting/SKILL.md")
            for name in members
        ):
            raise ValueError(f"{path}: missing Agent Skills")


def main() -> int:
    artifacts = sorted(
        path for path in Path("dist").iterdir() if path.suffix in {".whl", ".gz"}
    )
    if len(artifacts) != 2:
        raise SystemExit("expected one wheel and one sdist")
    for path in artifacts:
        validate_wheel(path) if path.suffix == ".whl" else validate_sdist(path)
        print(f"{path.name}: {path.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
