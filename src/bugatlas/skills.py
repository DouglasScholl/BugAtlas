"""Discover and validate portable BugAtlas Agent Skills."""

import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

from .knowledge.parsing import ParseError, parse_yaml_bytes

MAX_INSTRUCTION_LINES = 500
LEGACY_SKILLS = (
    "bug-discovery",
    "bug-investigation",
    "bug-reporting",
    "context-analysis",
    "edge-case-analysis",
    "exploratory-testing",
)
ROUTINE_SKILLS = ("bugatlas-routine", "qa-exploration")
PROFILES = {
    "legacy": LEGACY_SKILLS,
    "routine": ROUTINE_SKILLS,
    "routine-3": ROUTINE_SKILLS,
}
DEFAULT_PROFILE = "legacy"
REQUIRED_FILES = {
    "exploratory-testing": (
        "references/methodology.md",
        "references/session-mcp.md",
        "references/workflow.md",
        "references/stopping-criteria.md",
        "assets/exploration-charter.md",
        "assets/session-summary.md",
    ),
    "context-analysis": (
        "references/context-model.md",
        "references/playwright-inspection.md",
    ),
    "bug-discovery": (
        "references/bugatlas-mcp.md",
        "references/risk-prioritization.md",
    ),
    "edge-case-analysis": (
        "references/exploration-dimensions.md",
        "references/reasoning-examples.md",
    ),
    "bug-investigation": (
        "references/test-oracles.md",
        "references/evidence-standards.md",
    ),
    "bug-reporting": ("assets/bug-report.md", "assets/bug-report.schema.json"),
    "qa-exploration": (
        "references/relationships-and-invariants.md",
        "references/choosing-what-to-test.md",
        "references/variation-and-depth.md",
        "references/oracles-and-evidence.md",
        "references/outcomes-and-stopping.md",
        "references/functional-observability.md",
    ),
    "bugatlas-routine": ("references/routine-contract.md", "references/own-tests.md"),
}
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ALLOWED_FIELDS = {
    "name",
    "description",
    "license",
    "compatibility",
    "metadata",
    "allowed-tools",
}


@dataclass(frozen=True)
class SkillIssue:
    path: Path
    code: str
    message: str


@dataclass
class SkillValidation:
    count: int = 0
    issues: list[SkillIssue] = field(default_factory=list)

    def issue(self, path: Path, code: str, message: str) -> None:
        self.issues.append(SkillIssue(path, code, message))


class SkillMarkdown(MarkdownIt):
    def validateLink(self, url: str) -> bool:
        # Validation must see unsafe destinations that MarkdownIt normally hides.
        return True


MARKDOWN = SkillMarkdown("commonmark")


def _frontmatter(source: str) -> tuple[dict[str, object], str]:
    lines = source.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ParseError("expected YAML frontmatter between leading --- lines")
    end = lines.index("---", 1)
    parsed = parse_yaml_bytes("\n".join(lines[1:end]).encode("utf-8"))
    if not isinstance(parsed, dict):
        raise ParseError("frontmatter must be a YAML mapping")
    return parsed, "\n".join(lines[end + 1 :])


def _validate_metadata(
    metadata: dict[str, object], skill: Path, path: Path, result: SkillValidation
) -> str | None:
    for key in sorted(metadata.keys() - ALLOWED_FIELDS):
        result.issue(path, "unsupported_metadata", f"unsupported field {key!r}")
    for key, limit in (("description", 1024), ("compatibility", 500)):
        if key == "compatibility" and key not in metadata:
            continue
        value = metadata.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            result.issue(
                path, "invalid_metadata", f"{key} must be 1–{limit} characters"
            )
    for key in ("license", "allowed-tools"):
        if key in metadata and (
            not isinstance(metadata[key], str) or not str(metadata[key]).strip()
        ):
            result.issue(path, "invalid_metadata", f"{key} must be a non-empty string")
    extra = metadata.get("metadata")
    if "metadata" in metadata and (
        not isinstance(extra, dict)
        or any(not isinstance(value, str) for value in extra.values())
    ):
        result.issue(path, "invalid_metadata", "metadata must map strings to strings")

    name = metadata.get("name")
    if not isinstance(name, str) or len(name) > 64 or not SKILL_NAME.fullmatch(name):
        result.issue(
            path,
            "invalid_name",
            "name must use 1–64 lowercase ASCII letters, digits and single hyphens",
        )
        return None
    if name != skill.name:
        result.issue(path, "directory_mismatch", f"directory must be named {name!r}")
    return name


def _local_target(url: str, document: Path, skill: Path) -> Path | None:
    parts = urlsplit(url)
    if parts.scheme in {"https", "http", "mailto"}:
        return None
    decoded = unquote(parts.path, errors="strict")
    relative = PurePosixPath(decoded)
    if (
        parts.scheme
        or parts.netloc
        or relative.is_absolute()
        or any(char in decoded for char in "\\:\x00")
    ):
        raise ValueError("use a portable, relative path within this skill")
    if not decoded:
        return None
    target = document.parent / relative
    if not target.resolve().is_relative_to(skill):
        raise ValueError("destination is outside this skill")
    return target


def _validate_links(
    source: str, document: Path, skill: Path, result: SkillValidation
) -> None:
    tokens = MARKDOWN.parse(source)
    links = {
        destination
        for token in tokens
        for child in token.children or []
        if child.type in {"link_open", "image"}
        and isinstance(
            destination := child.attrGet(
                "href" if child.type == "link_open" else "src"
            ),
            str,
        )
    }
    for url in sorted(links):
        try:
            target = _local_target(url, document, skill)
            if target is not None and not target.is_file():
                result.issue(document, "missing_reference", f"missing file {url!r}")
        except (OSError, RuntimeError, ValueError) as error:
            result.issue(document, "invalid_reference", f"{url!r}: {error}")


def _validate_skill(skill: Path, result: SkillValidation) -> str | None:
    if skill.is_symlink() or not skill.is_dir():
        result.issue(skill, "invalid_directory", "expected a direct skill directory")
        return None
    instruction = skill / "SKILL.md"
    if not instruction.is_file():
        result.issue(instruction, "missing_instruction", "required SKILL.md is missing")
    for relative in REQUIRED_FILES.get(skill.name, ()):
        required = skill / relative
        if not required.is_file():
            result.issue(
                required, "missing_asset", "required distribution file is missing"
            )

    files = sorted(
        path for path in skill.rglob("*") if path.is_symlink() or not path.is_dir()
    )
    name = None
    for path in files:
        if path.is_symlink() or not path.is_file():
            result.issue(
                path, "invalid_file", "distribute regular files without symlinks"
            )
            continue
        try:
            if path.stat().st_size == 0:
                result.issue(
                    path, "empty_file", "distributed files must contain content"
                )
                continue
            if path.suffix.lower() not in {".md", ".json", ".yaml", ".yml", ".txt"}:
                continue
            source = path.read_text(encoding="utf-8")
            if not source.strip():
                result.issue(
                    path, "empty_file", "distributed files must contain content"
                )
                continue
            if path == instruction:
                if len(source.splitlines()) > MAX_INSTRUCTION_LINES:
                    result.issue(
                        path,
                        "instruction_size",
                        f"keep SKILL.md within {MAX_INSTRUCTION_LINES} lines",
                    )
                metadata, source = _frontmatter(source)
                name = _validate_metadata(metadata, skill, path, result)
                if not source.strip():
                    result.issue(
                        path,
                        "empty_instruction",
                        "instructions are required after frontmatter",
                    )
            if path.suffix.lower() == ".md":
                _validate_links(source, path, skill, result)
        except ParseError as error:
            result.issue(path, "invalid_frontmatter", str(error))
        except (OSError, UnicodeError) as error:
            result.issue(path, "read_error", str(error))
    return name


def validate_skills(root: Path, *, standalone: bool = False) -> SkillValidation:
    """Check the suite inventory, or one independently distributed skill."""
    result = SkillValidation()
    if root.is_symlink() or not root.is_dir():
        result.issue(root, "invalid_directory", "expected a direct skills directory")
        return result
    root = root.resolve()
    directories = (
        [root]
        if standalone
        else sorted(
            path for path in root.iterdir() if path.is_dir() or path.is_symlink()
        )
    )
    if not standalone:
        for missing in sorted(
            REQUIRED_FILES.keys() - {path.name for path in directories}
        ):
            result.issue(
                root / missing, "missing_skill", "required skill directory is missing"
            )
    seen: set[str] = set()
    for skill in directories:
        name = _validate_skill(skill, result)
        if name is None:
            continue
        if name in seen:
            result.issue(
                skill / "SKILL.md", "duplicate_name", f"duplicate skill name {name!r}"
            )
        seen.add(name)
    result.count = len(directories)
    return result
