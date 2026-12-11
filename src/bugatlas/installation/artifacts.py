"""Installation bundles, release manifests and the private GitHub release channel."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BUNDLE_DIR = "bugatlas-bundle"
MANIFEST = "bugatlas-release.json"
DEFAULT_REPOSITORY = "DouglasScholl/BugAtlas"
_COMMIT = re.compile(r"[0-9a-f]{40}")


class ArtifactError(ValueError):
    """An artifact is missing, malformed or fails an integrity check."""


class ChannelUnavailable(RuntimeError):
    """The authorized release channel cannot be reached from this computer."""


@dataclass(frozen=True)
class Bundle:
    root: Path
    version: str
    source_commit: str
    platform: str
    arch: str
    repository: str
    python: str

    @property
    def runtime(self) -> Path:
        return self.root / "runtime"

    @property
    def python_executable(self) -> Path:
        return runtime_python(self.runtime)


def platform_tag() -> tuple[str, str]:
    system = "windows" if sys.platform == "win32" else sys.platform
    machine = platform.machine().lower()
    arch = {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}.get(
        machine, machine
    )
    return system, arch


def runtime_python(runtime: Path) -> Path:
    if sys.platform == "win32":
        return runtime / "python.exe"
    return runtime / "bin" / "python3"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_bundle(directory: Path) -> Bundle:
    """Read and validate an extracted bundle directory."""
    path = directory / "bundle.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ArtifactError(
            f"{directory} is not a BugAtlas installation bundle."
        ) from error
    fields = ("version", "source_commit", "platform", "arch", "repository", "python")
    if not isinstance(data, dict) or not all(
        isinstance(data.get(name), str) for name in fields
    ):
        raise ArtifactError("The bundle metadata is incomplete.")
    if not _COMMIT.fullmatch(data["source_commit"]):
        raise ArtifactError("The bundle does not record an exact source revision.")
    bundle = Bundle(directory, *(data[name] for name in fields))
    expected = platform_tag()
    if (bundle.platform, bundle.arch) != expected:
        raise ArtifactError(
            f"This bundle is for {bundle.platform}-{bundle.arch}; this computer is "
            f"{expected[0]}-{expected[1]}."
        )
    if not bundle.python_executable.is_file():
        raise ArtifactError("The bundle runtime is missing its Python executable.")
    return bundle


def extract(archive: Path, destination: Path) -> Path:
    """Safely extract a bundle archive and return the bundle directory."""
    destination.mkdir(parents=True, exist_ok=True)
    try:
        if archive.name.endswith(".zip"):
            with zipfile.ZipFile(archive) as source:
                base = destination.resolve()
                for member in source.namelist():
                    target = (destination / member).resolve()
                    if not target.is_relative_to(base):
                        raise ArtifactError("The bundle archive contains unsafe paths.")
                source.extractall(destination)
        elif archive.name.endswith((".tar.gz", ".tgz")):
            with tarfile.open(archive) as source:
                source.extractall(destination, filter="data")
        else:
            raise ArtifactError(
                f"{archive.name} is not a BugAtlas bundle (.tar.gz or .zip)."
            )
    except (tarfile.TarError, zipfile.BadZipFile, EOFError) as error:
        raise ArtifactError(
            f"{archive.name} is damaged or incomplete. Download it again."
        ) from error
    except OSError as error:
        raise ArtifactError(
            f"Could not extract {archive.name}: {error.strerror or error}. Check free disk space."
        ) from error
    bundle = destination / BUNDLE_DIR
    if not bundle.is_dir():
        raise ArtifactError(f"{archive.name} does not contain a BugAtlas bundle.")
    return bundle


def read_manifest(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ArtifactError(f"Cannot read release manifest {path}.") from error
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("version"), str)
        or not isinstance(data.get("source_commit"), str)
        or not _COMMIT.fullmatch(data["source_commit"])
        or not isinstance(data.get("artifacts"), list)
    ):
        raise ArtifactError("The release manifest is malformed.")
    return data


def manifest_artifact(manifest: dict[str, Any], name: str) -> dict[str, Any] | None:
    for item in manifest["artifacts"]:
        if isinstance(item, dict) and item.get("name") == name:
            return item
    return None


def bundle_name(version: str) -> str:
    system, arch = platform_tag()
    suffix = "zip" if system == "windows" else "tar.gz"
    return f"bugatlas-{version}-{system}-{arch}.{suffix}"


def verify_digest(path: Path, expected: str) -> None:
    if sha256(path) != expected.lower():
        raise ArtifactError(
            f"Integrity check failed for {path.name}: its SHA-256 does not match the "
            "approved release. Nothing was changed. Download it again from the approved release."
        )


# ---------------------------------------------------------------------------
# Private GitHub release channel, through the user's existing GitHub CLI login.


def _gh(*args: str, timeout: int = 120) -> str:
    executable = shutil.which("gh")
    if executable is None:
        raise ChannelUnavailable(
            "The release channel needs the GitHub CLI (gh), which is not installed. "
            "Install it from https://cli.github.com and sign in with `gh auth login`, "
            "or download the update from the private release page and run "
            "`bugatlas update --from <downloaded file>`."
        )
    try:
        result = subprocess.run(
            [executable, *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ChannelUnavailable(f"GitHub CLI did not respond: {error}") from None
    if result.returncode != 0:
        message = (result.stderr or result.stdout).strip().splitlines()
        reason = message[-1] if message else f"exit status {result.returncode}"
        if "auth login" in reason or "authenticat" in reason.lower():
            reason = "GitHub CLI is not signed in. Run `gh auth login`."
        raise ChannelUnavailable(
            f"The private release channel is unavailable: {reason}"
        )
    return result.stdout


def latest_release(repository: str) -> dict[str, Any]:
    """Return the newest published release that carries a BugAtlas manifest."""
    releases = json.loads(_gh("api", f"repos/{repository}/releases?per_page=20"))
    for release in releases if isinstance(releases, list) else []:
        if release.get("draft"):
            continue
        names = {asset.get("name") for asset in release.get("assets", [])}
        if MANIFEST in names:
            return dict(release)
    raise ChannelUnavailable(
        f"No published BugAtlas release with {MANIFEST} was found in {repository}."
    )


def download(repository: str, tag: str, name: str, directory: Path) -> Path:
    _gh(
        "release",
        "download",
        tag,
        "--repo",
        repository,
        "--pattern",
        name,
        "--dir",
        str(directory),
        "--clobber",
        timeout=900,
    )
    path = directory / name
    if not path.is_file():
        raise ChannelUnavailable(f"{name} was not downloaded from release {tag}.")
    return path


def tag_commit(repository: str, tag: str) -> str:
    return _gh("api", f"repos/{repository}/commits/{tag}", "--jq", ".sha").strip()


IN_USE: set[Path] = set()


def working_directory(root: Path) -> Path:
    """Create a download area that leftover cleanup in this process leaves alone."""
    root.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix=".download-", dir=root))
    IN_USE.add(path.resolve())
    return path


def compare_versions(left: str, right: str) -> int | None:
    """Compare simple PEP 440 versions; ``None`` when either cannot be parsed."""
    pattern = re.compile(
        r"^(\d+(?:\.\d+)*)(?:(a|b|rc)(\d+))?(?:\.post(\d+))?(?:\.dev(\d+))?$"
    )

    def key(value: str) -> tuple[Any, ...] | None:
        match = pattern.fullmatch(value)
        if not match:
            return None
        release = tuple(int(part) for part in match.group(1).split("."))
        release += (0,) * (6 - len(release))
        pre = {"a": 0, "b": 1, "rc": 2}.get(match.group(2) or "", 3)
        pre_n = int(match.group(3) or 0)
        post = int(match.group(4) or -1)
        dev = int(match.group(5)) if match.group(5) is not None else float("inf")
        if match.group(5) is not None and match.group(2) is None and post < 0:
            pre = -1  # 1.0.dev1 sorts before 1.0a1
        return (release, pre, pre_n, post, dev)

    a, b = key(left), key(right)
    if a is None or b is None:
        return None
    return (a > b) - (a < b)
