"""Render bugatlas-install.sh for one Linux bundle (pins its name and SHA-256)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path

TEMPLATE = (
    Path(__file__).resolve().parents[1] / "packaging/linux/bugatlas-install.sh.in"
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repository", default="DouglasScholl/BugAtlas")
    args = parser.parse_args()
    with tarfile.open(args.bundle) as archive:
        member = archive.extractfile("bugatlas-bundle/bundle.json")
        assert member is not None
        metadata = json.load(member)
    with args.bundle.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    values = {
        "VERSION": metadata["version"],
        "SOURCE_COMMIT": metadata["source_commit"],
        "TAG": f"v{metadata['version']}",
        "REPOSITORY": args.repository,
        "BUNDLE_NAME": args.bundle.name,
        "BUNDLE_SHA256": digest,
    }
    for value in values.values():
        if not re.fullmatch(r"[A-Za-z0-9._/+-]+", value):
            raise SystemExit(f"Unsafe installer value: {value!r}")
    text = TEMPLATE.read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    if re.search(r"@[A-Z_]+@", text):
        raise SystemExit("Unrendered placeholder in the installer template")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8", newline="\n")
    args.output.chmod(0o755)
    print(json.dumps({"name": args.output.name, **values}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
