"""Build provenance follows loaded sources and checks the local Python files."""

import subprocess

from bugatlas.provenance import _checkout


def test_source_tree_is_distinct_from_cwd(tmp_path, monkeypatch):
    root = tmp_path / "fiction"
    package = root / "src" / "bugatlas"
    package.mkdir(parents=True)
    marker = package / "provenance.py"
    marker.write_text("# fictional\n")
    assert _checkout(package) == "unknown"

    def git(*args):
        subprocess.run(["git", *args], cwd=root, check=True)

    git("init", "-q")
    git("add", "src")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "Lab",
    )
    monkeypatch.chdir(tmp_path)
    assert _checkout(package) == "editable"
    marker.write_text("# changed\n")
    assert _checkout(package) == "modified"
    marker.write_text("# fictional\n")
    (package / "extra.py").touch()
    assert _checkout(package) == "modified"


def test_wheel_record_detects_deleted_and_edited_modules(tmp_path, monkeypatch):
    import base64
    import hashlib
    from importlib.metadata import PathDistribution

    from bugatlas import provenance

    pkg = tmp_path / "bugatlas"
    pkg.mkdir()
    info = tmp_path / "bugatlas.dist-info"
    info.mkdir()
    rows = []
    for filename in ["provenance.py", "_build.json", "other.py"]:
        data = filename.encode()
        (pkg / filename).write_bytes(data)
        expected = (
            base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        )
        rows.append(f"bugatlas/{filename},sha256={expected},{len(data)}\n")
    record = info / "RECORD"
    record.write_text("".join(rows))
    monkeypatch.setattr(provenance, "__file__", str(pkg / "provenance.py"))
    monkeypatch.setattr(
        provenance.metadata, "distribution", lambda name: PathDistribution(info)
    )
    monkeypatch.setattr(provenance, "installed_source_revision", lambda: "a" * 40)
    assert provenance.package_source() == ("packaged", "a" * 40)
    (pkg / "other.py").write_text("# edit")
    assert provenance.package_source() == ("modified", None)
    (pkg / "other.py").unlink()
    assert provenance.package_source() == ("modified", None)
    record.write_text("malformed")
    assert provenance.package_source() == ("unknown", None)
