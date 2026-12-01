from pathlib import Path
from shutil import copytree

import pytest

from bugatlas.cli import main
from bugatlas.skills import REQUIRED_FILES, validate_skills

ROOT = Path(__file__).resolve().parents[2] / "skills"
HEADER = "---\nname: sample\ndescription: Find a small example.\n---\n"


@pytest.fixture
def skill(tmp_path: Path) -> Path:
    directory = tmp_path / "sample"
    directory.mkdir()
    (directory / "SKILL.md").write_text(HEADER + "# Instructions\n", encoding="utf-8")
    return directory


def test_discover_and_validate_independent_distributions(tmp_path: Path) -> None:
    suite = validate_skills(ROOT)
    assert suite.count == len(REQUIRED_FILES) == 6
    assert not suite.issues
    for name in REQUIRED_FILES:
        installed = tmp_path / name
        copytree(ROOT / name, installed)
        result = validate_skills(installed, standalone=True)
        assert result.count == 1
        assert not result.issues


@pytest.mark.parametrize(
    ("source", "codes"),
    [
        ("Plain text", {"invalid_frontmatter"}),
        ("---\n- list\n---\n# Instructions", {"invalid_frontmatter"}),
        (HEADER.replace("name: sample", "name: [invalid"), {"invalid_frontmatter"}),
        (
            HEADER.replace("name: sample", "name: sample\nname: sample"),
            {"invalid_frontmatter"},
        ),
        ("---\n---\n# Instructions", {"invalid_frontmatter"}),
        ("---\n{}\n---\n# Instructions", {"invalid_name", "invalid_metadata"}),
        (HEADER.replace("sample", "sample--tool") + "# Instructions", {"invalid_name"}),
        (HEADER.replace("sample", "other") + "# Instructions", {"directory_mismatch"}),
        (HEADER.replace("sample", "s" * 65) + "# Instructions", {"invalid_name"}),
        (
            HEADER.replace("Find a small example.", "a" * 1025) + "# Instructions",
            {"invalid_metadata"},
        ),
        (HEADER, {"empty_instruction"}),
        (HEADER + "# H\n" * 500, {"instruction_size"}),
        (
            HEADER.replace("name: sample", "name: sample\nunknown: true")
            + "# Instructions",
            {"unsupported_metadata"},
        ),
        (
            HEADER.replace(
                "name: sample",
                "name: sample\nmetadata: {version: 1}\nlicense: 10\ncompatibility: ''",
            )
            + "# Instructions",
            {"invalid_metadata"},
        ),
        (
            HEADER.replace(
                "name: sample",
                "name: sample\nmetadata: {version: '1'}\nlicense: MIT\ncompatibility: An example\nallowed-tools: Read",
            )
            + "# Instructions",
            set(),
        ),
    ],
)
def test_metadata_and_instruction_errors(
    skill: Path, source: str, codes: set[str]
) -> None:
    (skill / "SKILL.md").write_text(source, encoding="utf-8")
    assert {
        issue.code for issue in validate_skills(skill, standalone=True).issues
    } == codes


def test_copy_detects_missing_required_asset_and_skill(tmp_path: Path) -> None:
    copied = tmp_path / "skills"
    copytree(ROOT, copied)
    (copied / "bug-reporting" / "assets" / "bug-report.schema.json").unlink()
    (copied / "bug-discovery" / "SKILL.md").unlink()
    (copied / "edge-case-analysis").rename(tmp_path / "edge-case-analysis")
    issues = {issue.code for issue in validate_skills(copied).issues}
    assert issues == {
        "missing_asset",
        "missing_reference",
        "missing_instruction",
        "missing_skill",
    }


def test_duplicate_skill_name(skill: Path) -> None:
    copytree(skill, skill.parent / "duplicate")
    codes = {issue.code for issue in validate_skills(skill.parent).issues}
    assert {"directory_mismatch", "duplicate_name"} <= codes


def test_resolve_real_markdown_links(skill: Path) -> None:
    (skill / "assets").mkdir()
    (skill / "assets" / "pair (A).txt").write_text("included", encoding="utf-8")
    (skill / "assets" / "guide.md").write_text(
        "[main](../SKILL.md)\n", encoding="utf-8"
    )
    (skill / "SKILL.md").write_text(
        HEADER
        + """[pair][file] [section](#example) [external](https://example.org)
[guide](assets/guide.md)

[file]: <assets/pair (A).txt>

`[inline example](missing.md)`

```markdown
[example](missing.md)
```
""",
        encoding="utf-8",
    )
    assert not validate_skills(skill, standalone=True).issues


@pytest.mark.parametrize(
    "bad_link",
    [
        "../sibling.txt",
        "%2E%2E/sibling.txt",
        "/absolute.txt",
        "C:/outside.txt",
        "C:%5Coutside.txt",
        "file:///etc/example",
        "//host/share",
        "assets%5Cmissing.txt",
        "assets/%00",
    ],
)
def test_reject_nonportable_paths(skill: Path, bad_link: str) -> None:
    (skill / "SKILL.md").write_text(HEADER + f"[bad]({bad_link})\n", encoding="utf-8")
    diagnostic = validate_skills(skill, standalone=True).issues
    assert len(diagnostic) == 1
    assert diagnostic[0].code == "invalid_reference"


def test_missing_links_empty_files_and_bad_encoding(skill: Path) -> None:
    (skill / "SKILL.md").write_text(
        HEADER + "![not included](picture.png) [not a file](assets/)\n",
        encoding="utf-8",
    )
    (skill / "assets").mkdir()
    (skill / "assets" / "blank.md").write_text("  \n", encoding="utf-8")
    (skill / "assets" / "empty.png").touch()
    (skill / "assets" / "invalid.md").write_bytes(b"\xff")
    outcome = validate_skills(skill, standalone=True).issues
    assert sorted(issue.code for issue in outcome) == [
        "empty_file",
        "empty_file",
        "missing_reference",
        "missing_reference",
        "read_error",
    ]


def test_reject_symlink_to_external_asset(skill: Path) -> None:
    outside = skill.parent / "external.txt"
    outside.write_text("do not include", encoding="utf-8")
    try:
        (skill / "linked.txt").symlink_to(outside)
    except OSError as error:
        pytest.skip(f"symlinks unavailable: {error}")
    (skill / "SKILL.md").write_text(HEADER + "[linked](linked.txt)\n", encoding="utf-8")
    assert {issue.code for issue in validate_skills(skill, standalone=True).issues} == {
        "invalid_file",
        "invalid_reference",
    }


def test_skills_cli(skill: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["skills", "validate", "--root", str(ROOT)]) == 0
    assert capsys.readouterr().out == "Skill validation: passed (6 skills)\n"
    assert main(["skills", "validate", "--skill", str(skill)]) == 0
    assert capsys.readouterr().out == "Skill validation: passed (1 skill)\n"
    assert main(["skills", "validate", "--skill", str(skill / "missing")]) == 1
    assert "[invalid_directory]" in capsys.readouterr().err
    with pytest.raises(SystemExit) as error:
        main(["skills", "validate", "--root", str(ROOT), "--skill", str(skill)])
    assert error.value.code == 2
