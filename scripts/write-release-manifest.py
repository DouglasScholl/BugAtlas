"""Write bugatlas-release.json and SHA256SUMS for a prepared private release directory."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

KINDS = (
    (re.compile(r"^BugAtlas-Setup\.exe$"), "windows-installer", "windows", "x86_64"),
    (re.compile(r"^bugatlas-install\.sh$"), "linux-installer", "linux", "x86_64"),
    (
        re.compile(r"^bugatlas-.+-(linux|windows)-(x86_64|aarch64)\.(tar\.gz|zip)$"),
        "bundle",
        None,
        None,
    ),
    (re.compile(r"^bugatlas-.+-py3-none-any\.whl$"), "wheel", "any", "any"),
    (re.compile(r"^bugatlas-.+\.tar\.gz$"), "sdist", "any", "any"),
)


def bundle_metadata(path: Path) -> dict[str, str]:
    if path.name.endswith(".zip"):
        with zipfile.ZipFile(path) as archive:
            return dict(json.loads(archive.read("bugatlas-bundle/bundle.json")))
    with tarfile.open(path) as archive:
        member = archive.extractfile("bugatlas-bundle/bundle.json")
        assert member is not None
        return dict(json.load(member))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--repository", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        raise SystemExit("--commit must be a full source revision")
    artifacts = []
    python = None
    for path in sorted(args.directory.iterdir()):
        if path.name in {"bugatlas-release.json", "SHA256SUMS"} or not path.is_file():
            continue
        for pattern, kind, system, arch in KINDS:
            match = pattern.match(path.name)
            if not match:
                continue
            if kind == "bundle":
                metadata = bundle_metadata(path)
                if (metadata["version"], metadata["source_commit"]) != (
                    args.version,
                    args.commit,
                ):
                    raise SystemExit(
                        f"{path.name} was built from another version or revision"
                    )
                system, arch, python = (
                    metadata["platform"],
                    metadata["arch"],
                    metadata["python"],
                )
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            artifacts.append(
                {
                    "name": path.name,
                    "kind": kind,
                    "platform": system,
                    "arch": arch,
                    "sha256": digest,
                    "size": path.stat().st_size,
                }
            )
            break
        else:
            raise SystemExit(f"Unexpected file in the release directory: {path.name}")
    required = {"windows-installer", "linux-installer", "bundle", "wheel"}
    missing = required - {item["kind"] for item in artifacts}
    if missing:
        raise SystemExit(f"Release is missing: {', '.join(sorted(missing))}")
    manifest = {
        "schema": 1,
        "name": "bugatlas",
        "version": args.version,
        "source_commit": args.commit,
        "repository": args.repository,
        "tag": f"v{args.version}",
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "python": python,
        "supported_platforms": sorted(
            {
                f"{item['platform']}-{item['arch']}"
                for item in artifacts
                if item["kind"] == "bundle"
            }
        ),
        "artifacts": artifacts,
    }
    (args.directory / "bugatlas-release.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    (args.directory / "SHA256SUMS").write_text(
        "".join(f"{item['sha256']}  {item['name']}\n" for item in artifacts),
        encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
