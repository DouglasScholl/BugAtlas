"""Build a self-contained BugAtlas installation bundle for the current platform.

The bundle holds a relocatable CPython runtime (python-build-standalone, fetched
and checksum-verified by a pinned uv) with BugAtlas and its locked runtime
dependencies installed. The installers copy it; users need no Python, Git or uv.

    python scripts/build-installer-bundle.py --wheel dist/bugatlas-*.whl --output out
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = (ROOT / "packaging" / "python-version").read_text(encoding="utf-8").strip()
REPOSITORY = "DouglasScholl/BugAtlas"
PRUNE = ("test", "idlelib", "tkinter", "turtledemo", "lib2to3", "ensurepip")


def run(*command: str | Path, **kwargs: object) -> str:
    result = subprocess.run(
        [str(part) for part in command],
        check=False,
        text=True,
        capture_output=True,
        **kwargs,  # type: ignore[arg-type]
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(
            f"Command failed ({result.returncode}): {command[0]} {command[1:4]}"
        )
    return result.stdout


def platform_tag() -> tuple[str, str]:
    system = "windows" if sys.platform == "win32" else sys.platform
    machine = platform.machine().lower()
    return system, {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}.get(
        machine, machine
    )


def wheel_metadata(wheel: Path) -> dict[str, str]:
    with zipfile.ZipFile(wheel) as archive:
        data = json.loads(archive.read("bugatlas/_build.json"))
    if not isinstance(data, dict) or len(str(data.get("source_commit"))) != 40:
        raise SystemExit("Build the wheel with scripts/build-private-distribution.py.")
    return {
        "version": str(data["version"]),
        "source_commit": str(data["source_commit"]),
    }


def fetch_runtime(work: Path) -> Path:
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("uv is required to fetch the pinned Python runtime")
    target = work / "python"
    run(uv, "python", "install", PYTHON, "--install-dir", target, "--no-bin")
    found = [
        p
        for p in target.iterdir()
        if p.is_dir() and p.name.startswith(f"cpython-{PYTHON}")
    ]
    if len(found) != 1:
        raise SystemExit(f"Could not locate the CPython {PYTHON} runtime in {target}")
    return found[0]


def python_in(runtime: Path) -> Path:
    return (
        runtime / "python.exe"
        if sys.platform == "win32"
        else runtime / "bin" / "python3"
    )


def prune(runtime: Path) -> None:
    stdlib = (
        runtime / "Lib"
        if sys.platform == "win32"
        else next((runtime / "lib").glob("python3.*"))
    )
    for name in PRUNE:
        shutil.rmtree(stdlib / name, ignore_errors=True)
    # Console scripts embed the build path and do not survive relocation. The
    # installers always run ``python -I -m bugatlas``.
    if sys.platform == "win32":
        shutil.rmtree(runtime / "Scripts", ignore_errors=True)
    else:
        for item in (runtime / "bin").iterdir():
            if not item.name.startswith("python"):
                item.unlink()


def install(runtime: Path, wheel: Path, work: Path) -> None:
    uv = shutil.which("uv")
    assert uv is not None
    requirements = work / "requirements.txt"
    requirements.write_text(
        run(
            uv,
            "export",
            "--locked",
            "--no-dev",
            "--no-emit-project",
            "--format",
            "requirements-txt",
            cwd=ROOT,
        ),
        encoding="utf-8",
    )
    python = python_in(runtime)
    pip = [
        python,
        "-I",
        "-m",
        "pip",
        "--disable-pip-version-check",
        "install",
        "--no-warn-script-location",
    ]
    run(*pip, "--require-hashes", "--only-binary=:all:", "-r", requirements)
    run(*pip, "--no-deps", "--no-index", wheel)
    run(python, "-I", "-m", "pip", "check")


def archive(bundle: Path, output: Path, name: str) -> Path:
    if name.endswith(".zip"):
        target = output / name
        with zipfile.ZipFile(
            target, "w", zipfile.ZIP_DEFLATED, compresslevel=9
        ) as stream:
            for path in sorted(bundle.rglob("*")):
                stream.write(path, Path("bugatlas-bundle") / path.relative_to(bundle))
        return target
    target = output / name
    with tarfile.open(target, "w:gz", compresslevel=9) as stream:
        stream.add(bundle, arcname="bugatlas-bundle")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--keep-directory",
        action="store_true",
        help="Also keep the unpacked bundle (used by the Windows installer)",
    )
    args = parser.parse_args()
    metadata = wheel_metadata(args.wheel)
    system, arch = platform_tag()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bugatlas-bundle-") as directory:
        work = Path(directory)
        bundle = work / "bugatlas-bundle"
        source = fetch_runtime(work)
        shutil.copytree(source, bundle / "runtime", symlinks=True)
        runtime = bundle / "runtime"
        # The bundle runtime is private to BugAtlas, not a uv-managed interpreter.
        for marker in runtime.rglob("EXTERNALLY-MANAGED"):
            marker.unlink()
        install(runtime, args.wheel.resolve(), work)
        prune(runtime)
        python = python_in(runtime)
        identity = json.loads(
            run(python, "-I", "-m", "bugatlas", "version", "--format", "json")
        )
        if identity.get("source_commit") != metadata["source_commit"]:
            raise SystemExit("The runtime does not report the wheel's source revision.")
        (bundle / "bundle.json").write_text(
            json.dumps(
                {
                    **metadata,
                    "platform": system,
                    "arch": arch,
                    "repository": os.environ.get("GITHUB_REPOSITORY", REPOSITORY),
                    "python": identity["python"],
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        suffix = "zip" if system == "windows" else "tar.gz"
        name = f"bugatlas-{metadata['version']}-{system}-{arch}.{suffix}"
        target = archive(bundle, args.output, name)
        if args.keep_directory:
            destination = args.output / "bugatlas-bundle"
            shutil.rmtree(destination, ignore_errors=True)
            shutil.copytree(bundle, destination, symlinks=True)
    with target.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    print(
        json.dumps(
            {
                "name": target.name,
                "sha256": digest,
                "size": target.stat().st_size,
                **metadata,
                "platform": system,
                "arch": arch,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
