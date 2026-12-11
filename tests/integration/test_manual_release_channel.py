"""A release assembled by hand, as in docs/RELEASING_INSTALLERS.md, works with `bugatlas update`.

The release directory is written by the real ``scripts/write-release-manifest.py``.
A fake ``gh`` serves it the way GitHub serves a published release, so the
channel code runs unchanged; only activation (``deploy``) is replaced.
"""

import io
import json
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from bugatlas.installation import artifacts, lifecycle

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the fake gh is a POSIX script"
)

ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.2.0"
COMMIT = "a" * 40
INSTALLED = "1" * 40
REPOSITORY = "owner/private-repo"

FAKE_GH = """#!{python}
import json, os, shutil, sys
from pathlib import Path

release = Path(os.environ["FAKE_RELEASE_DIR"])
tag = "v" + os.environ["FAKE_VERSION"]
args = sys.argv[1:]
if args[:1] == ["api"] and "/releases?" in args[1]:
    assets = [{{"name": p.name}} for p in sorted(release.iterdir())]
    print(json.dumps([{{"tag_name": tag, "draft": False, "assets": assets}}]))
elif args[:1] == ["api"] and "/commits/" in args[1]:
    print(os.environ["FAKE_TAG_COMMIT"])
elif args[:2] == ["release", "download"] and args[2] == tag:
    name = args[args.index("--pattern") + 1]
    target = Path(args[args.index("--dir") + 1])
    if not (release / name).is_file():
        sys.exit("no assets match the file pattern")
    shutil.copy(release / name, target / name)
else:
    sys.exit("unexpected gh call: " + " ".join(args))
"""


def bundle_archive(path: Path, system: str, arch: str, commit: str) -> None:
    metadata = {
        "version": VERSION,
        "source_commit": commit,
        "platform": system,
        "arch": arch,
        "repository": REPOSITORY,
        "python": "3.12.13",
    }
    python = "runtime/python.exe" if system == "windows" else "runtime/bin/python3"
    files = {
        "bugatlas-bundle/bundle.json": json.dumps(metadata).encode(),
        f"bugatlas-bundle/{python}": b"",
    }
    if path.name.endswith(".zip"):
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return
    with tarfile.open(path, "w:gz") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o755
            archive.addfile(info, io.BytesIO(data))


@pytest.fixture
def release(tmp_path: Path) -> Path:
    """The private release directory of the manual procedure, with its manifest."""
    directory = tmp_path / "release"
    directory.mkdir()
    system, arch = artifacts.platform_tag()
    bundle_archive(directory / artifacts.bundle_name(VERSION), system, arch, COMMIT)
    bundle_archive(
        directory / f"bugatlas-{VERSION}-windows-x86_64.zip",
        "windows",
        "x86_64",
        COMMIT,
    )
    for name in (
        "BugAtlas-Setup.exe",
        "bugatlas-install.sh",
        f"bugatlas-{VERSION}-py3-none-any.whl",
        f"bugatlas-{VERSION}.tar.gz",
    ):
        (directory / name).write_bytes(name.encode())
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "write-release-manifest.py"),
            "--directory",
            str(directory),
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--repository",
            REPOSITORY,
        ],
        check=True,
        capture_output=True,
    )
    return directory


@pytest.fixture
def channel(tmp_path: Path, release: Path, monkeypatch: pytest.MonkeyPatch):
    tools = tmp_path / "tools"
    tools.mkdir()
    gh = tools / "gh"
    gh.write_text(FAKE_GH.format(python=sys.executable), encoding="utf-8")
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_RELEASE_DIR", str(release))
    monkeypatch.setenv("FAKE_VERSION", VERSION)
    monkeypatch.setenv("FAKE_TAG_COMMIT", COMMIT)

    root = tmp_path / "root"
    root.mkdir()
    lifecycle.write_state(
        root,
        {
            "schema": lifecycle.SCHEMA,
            "version": "1.0.0",
            "source_commit": INSTALLED,
            "repository": REPOSITORY,
            "slot": "1.0.0-old",
            "previous_slot": None,
        },
    )
    deployed: list[artifacts.Bundle] = []

    def fake_deploy(_options, bundle, _action, _force=False):
        deployed.append(bundle)
        return 0

    monkeypatch.setattr(lifecycle, "deploy", fake_deploy)
    return lifecycle.Options(root=root, yes=True), deployed


def test_manifest_lists_every_artifact_with_its_digest(release: Path) -> None:
    manifest = artifacts.read_manifest(release / artifacts.MANIFEST)
    assert (manifest["version"], manifest["source_commit"], manifest["tag"]) == (
        VERSION,
        COMMIT,
        f"v{VERSION}",
    )
    listed = {item["name"]: item["sha256"] for item in manifest["artifacts"]}
    assert listed == {
        path.name: artifacts.sha256(path)
        for path in release.iterdir()
        if path.name not in {artifacts.MANIFEST, "SHA256SUMS"}
    }
    sums = (release / "SHA256SUMS").read_text().splitlines()
    assert sorted(sums) == sorted(f"{d}  {n}" for n, d in listed.items())


def test_update_installs_a_manual_release(channel) -> None:
    options, deployed = channel
    assert lifecycle.update(options, None, check_only=False) == 0
    assert [(b.version, b.source_commit) for b in deployed] == [(VERSION, COMMIT)]


def test_update_check_reports_without_installing(channel) -> None:
    options, deployed = channel
    assert lifecycle.update(options, None, check_only=True) == 0
    assert deployed == []


def test_tag_on_another_revision_is_refused(channel, monkeypatch) -> None:
    options, deployed = channel
    monkeypatch.setenv("FAKE_TAG_COMMIT", "b" * 40)
    with pytest.raises(artifacts.ArtifactError, match="does not point to the revision"):
        lifecycle.update(options, None, check_only=False)
    assert deployed == []


def test_replaced_bundle_fails_integrity(channel, release: Path) -> None:
    options, deployed = channel
    bundle = release / artifacts.bundle_name(VERSION)
    system, arch = artifacts.platform_tag()
    bundle_archive(bundle, system, arch, "c" * 40)
    with pytest.raises(artifacts.ArtifactError, match="Integrity check failed"):
        lifecycle.update(options, None, check_only=False)
    assert deployed == []


def test_offline_update_from_downloaded_release_files(channel, release: Path) -> None:
    options, deployed = channel
    bundle = release / artifacts.bundle_name(VERSION)
    assert lifecycle.update(options, bundle, check_only=False) == 0
    assert [(b.version, b.source_commit) for b in deployed] == [(VERSION, COMMIT)]


def test_offline_update_refuses_a_manifest_from_another_release(
    channel, release: Path
) -> None:
    options, deployed = channel
    manifest = json.loads((release / artifacts.MANIFEST).read_text())
    for item in manifest["artifacts"]:
        item["sha256"] = "0" * 64
    (release / artifacts.MANIFEST).write_text(json.dumps(manifest))
    with pytest.raises(artifacts.ArtifactError, match="Integrity check failed"):
        lifecycle.update(options, release / artifacts.bundle_name(VERSION), False)
    assert deployed == []
