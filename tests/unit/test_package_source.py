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
