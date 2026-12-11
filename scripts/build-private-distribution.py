"""Build private BugAtlas distributions from an exact committed Git tree."""

import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    commit = subprocess.check_output(
        [
            "git",
            "rev-parse",
            "--verify",
            "--end-of-options",
            args.revision + "^{commit}",
        ],
        text=True,
    ).strip()
    uv = shutil.which("uv")
    if uv is None:
        parser.error("uv is required to build the approved artifacts")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bugatlas-build-") as workspace:
        tree = Path(workspace) / "source"
        tree.mkdir()
        archive = Path(workspace) / "source.tar"
        subprocess.run(["git", "archive", "--output", str(archive), commit], check=True)
        with tarfile.open(archive) as source:
            source.extractall(tree, filter="data")
        metadata = {
            "source_commit": commit,
            "version": tomllib.loads((tree / "pyproject.toml").read_text("utf-8"))[
                "project"
            ]["version"],
        }
        (tree / "src/bugatlas/_build.json").write_text(
            json.dumps(metadata, sort_keys=True) + "\n", encoding="utf-8"
        )
        staging = Path(workspace) / "dist"
        subprocess.run([uv, "build", "--out-dir", str(staging)], cwd=tree, check=True)
        for artifact in sorted(staging.iterdir()):
            if not artifact.name.endswith((".whl", ".tar.gz")):
                continue
            target = output / artifact.name
            with artifact.open("rb") as source, target.open("xb") as destination:
                shutil.copyfileobj(source, destination)
            with target.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            print(f"{digest}  {target.name}  {commit}")


if __name__ == "__main__":
    main()
