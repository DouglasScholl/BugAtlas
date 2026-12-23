"""Exercise the catalog with disposable, independently editable fixtures."""

import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from shutil import copyfile

import pytest
import yaml

from bugatlas.context import Query
from bugatlas.knowledge import CatalogValidationError, load_catalog
from bugatlas.retrieval import Retrieval

SOURCE = Path(__file__).resolve().parents[3] / "knowledge"
PATTERN = Path("patterns/data_integrity/DATA-001.yaml")
HEURISTIC = Path("heuristics/HEUR-005.yaml")
TAXONOMY = Path("taxonomy/vocabulary.yaml")


def write_yaml(path: Path, value: object) -> None:
    path.write_text(yaml.safe_dump(value, sort_keys=False), encoding="utf-8")


def edit_yaml(path: Path, edit: Callable[[dict], None]) -> None:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    edit(value)
    write_yaml(path, value)


@pytest.fixture
def knowledge(tmp_path: Path) -> Path:
    root = tmp_path / "knowledge"
    for relative in (TAXONOMY, HEURISTIC, PATTERN):
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        copyfile(SOURCE / relative, destination)
    edit_yaml(
        root / PATTERN,
        lambda pattern: pattern.update(
            related_patterns=[], related_heuristics=["HEUR-005"]
        ),
    )
    return root


def test_valid_fixture(knowledge: Path) -> None:
    catalog = load_catalog(knowledge)
    (pattern,) = catalog.patterns
    (heuristic,) = catalog.heuristics
    assert pattern.id == "DATA-001"
    assert pattern.risk.default == "high"
    assert pattern.oracles[0].basis == "documented_contract"
    assert heuristic.id == "HEUR-005"
    assert pattern.related_heuristics == [heuristic.id]
    assert pattern.category in heuristic.compatible_categories
    assert catalog.taxonomy.categories[pattern.category].prefix == "DATA"


def test_runtime_observability_patterns_have_oracles_exclusions_and_safe_evidence() -> (
    None
):
    catalog = load_catalog(SOURCE)
    patterns = {pattern.id: pattern for pattern in catalog.patterns}
    heuristics = {heuristic.id: heuristic for heuristic in catalog.heuristics}

    response_mismatch = patterns["RECOV-009"]
    feedback_gap = patterns["RECOV-010"]
    correlation = heuristics["HEUR-026"]
    assert response_mismatch.applicability.applies_when
    assert response_mismatch.applicability.does_not_apply_when
    assert response_mismatch.oracles[0].basis == "documented_contract"
    assert any("sanitized" in item.lower() for item in response_mismatch.evidence)
    assert any("replay" in item.lower() for item in response_mismatch.safety)
    assert feedback_gap.applicability.applies_when
    assert feedback_gap.applicability.does_not_apply_when
    assert feedback_gap.oracles[0].basis == "documented_contract"
    assert any("MCP" in item for item in feedback_gap.false_positives)
    assert "resilience" in correlation.compatible_categories
    assert any("missing entry" in item for item in correlation.limitations)


def test_explicit_heuristic_link_survives_category_mismatch(knowledge: Path) -> None:
    edit_yaml(
        knowledge / HEURISTIC,
        lambda heuristic: heuristic.update(compatible_categories=["search_filtering"]),
    )

    catalog = load_catalog(knowledge)
    (pattern,) = catalog.patterns
    (heuristic,) = catalog.heuristics
    pattern_categories = {pattern.category, *pattern.secondary_categories}
    assert pattern_categories.isdisjoint(heuristic.compatible_categories)
    assert pattern.related_heuristics == [heuristic.id]


@pytest.mark.parametrize(
    ("filename", "patch", "field", "code"),
    [
        (
            PATTERN,
            {"schema_version": "2.0"},
            "schema_version",
            "unsupported_schema_version",
        ),
        (
            PATTERN,
            {"risk": {"default": "urgent", "rationale": "Fixture."}},
            "risk.default",
            "literal_error",
        ),
        (PATTERN, {"category": "unknown"}, "category", "unknown_taxonomy_value"),
        (PATTERN, {"category": "business_logic"}, "id", "category_prefix"),
        (
            PATTERN,
            {"secondary_categories": ["data_integrity"]},
            "secondary_categories",
            "self_category",
        ),
        (
            PATTERN,
            {"related_patterns": ["DATA-999"]},
            "related_patterns.0",
            "missing_pattern",
        ),
        (
            PATTERN,
            {"related_patterns": ["DATA-001"]},
            "related_patterns",
            "self_reference",
        ),
        (
            PATTERN,
            {"related_heuristics": ["HEUR-999"]},
            "related_heuristics.0",
            "missing_heuristic",
        ),
        (PATTERN, {"tags": ["save", "save"]}, "tags.1", "duplicate_value"),
        (
            PATTERN,
            {"references": ["unlisted_source"]},
            "references.0",
            "unknown_taxonomy_value",
        ),
        (PATTERN, {"extra_note": "Unsupported field"}, "extra_note", "extra_forbidden"),
        (
            HEURISTIC,
            {"exploration_questions": []},
            "exploration_questions",
            "too_short",
        ),
        (
            HEURISTIC,
            {"components": ["unknown"]},
            "components.0",
            "unknown_taxonomy_value",
        ),
        (HEURISTIC, {"status": "draft"}, "status", "literal_error"),
        (
            TAXONOMY,
            {"schema_version": 1.0},
            "schema_version",
            "unsupported_schema_version",
        ),
    ],
)
def test_reports_file_field_and_issue(
    knowledge: Path, filename: Path, patch: dict, field: str, code: str
) -> None:
    edit_yaml(knowledge / filename, lambda value: value.update(patch))
    with pytest.raises(CatalogValidationError) as raised:
        load_catalog(knowledge)
    assert any(
        (issue.file, issue.field, issue.code)
        == ((knowledge / filename).as_posix(), field, code)
        for issue in raised.value.issues
    )


def test_reports_missing_fields_and_unregistered_facets(knowledge: Path) -> None:
    def change_pattern(pattern: dict) -> None:
        app = pattern["applicability"]
        app.update(components=["unknown"], conditions=["unknown"], domains=["unknown"])
        app.pop("operations")

    def change_heuristic(heuristic: dict) -> None:
        heuristic.pop("reasoning_principle")
        heuristic["operations"] = ["unknown"]

    edit_yaml(knowledge / PATTERN, change_pattern)
    edit_yaml(knowledge / HEURISTIC, change_heuristic)
    with pytest.raises(CatalogValidationError) as raised:
        load_catalog(knowledge)
    assert {(item.field, item.code) for item in raised.value.issues} == {
        ("applicability.operations", "missing"),
        ("reasoning_principle", "missing"),
    }
    edit_yaml(
        knowledge / PATTERN,
        lambda pattern: pattern["applicability"].update(operations=["read"]),
    )
    edit_yaml(
        knowledge / HEURISTIC,
        lambda heuristic: heuristic.update(reasoning_principle="Compare values."),
    )
    with pytest.raises(CatalogValidationError) as raised:
        load_catalog(knowledge)
    assert {(item.field, item.code) for item in raised.value.issues} == {
        (field, "unknown_taxonomy_value")
        for field in (
            "applicability.components.0",
            "applicability.conditions.0",
            "applicability.domains.0",
            "operations.0",
        )
    }


def test_duplicate_ids_and_wrong_paths_are_reported(knowledge: Path) -> None:
    pattern_duplicate = knowledge / "patterns/data_integrity/copy.yml"
    heuristic_duplicate = knowledge / "heuristics/copy.yaml"
    copyfile(knowledge / PATTERN, pattern_duplicate)
    copyfile(knowledge / HEURISTIC, heuristic_duplicate)
    with pytest.raises(CatalogValidationError) as raised:
        load_catalog(knowledge)
    assert Counter(item.code for item in raised.value.issues) == {
        "duplicate_id": 2,
        "entry_path": 2,
    }


def test_duplicate_category_prefix(knowledge: Path) -> None:
    edit_yaml(
        knowledge / TAXONOMY,
        lambda terms: terms["categories"]["resilience"].update(prefix="DATA"),
    )
    with pytest.raises(CatalogValidationError) as raised:
        load_catalog(knowledge)
    assert [(item.field, item.code) for item in raised.value.issues] == [
        ("categories.resilience.prefix", "duplicate_prefix"),
    ]


@pytest.mark.parametrize(
    "source",
    [
        b"field: [unfinished",
        b"!!python/object/apply:builtins.str [unsafe]",
        b"first: &alias value\nsecond: *alias\n",
        b"id: first\nid: second",
        b"true: non-string key",
        b"x: \xff",
        b"#" * (64 * 1024 + 1),
        b"key: value\n---\nkey: value\n",
    ],
)
def test_invalid_yaml_is_rejected(knowledge: Path, source: bytes) -> None:
    (knowledge / PATTERN).write_bytes(source)
    with pytest.raises(CatalogValidationError) as raised:
        load_catalog(knowledge)
    (issue,) = raised.value.issues
    assert issue.code == "yaml"
    assert issue.file == (knowledge / PATTERN).as_posix()


def test_missing_taxonomy_and_empty_collections_are_reported(knowledge: Path) -> None:
    (knowledge / TAXONOMY).unlink()
    (knowledge / PATTERN).unlink()
    (knowledge / HEURISTIC).unlink()
    (knowledge / "heuristics").rmdir()
    with pytest.raises(CatalogValidationError) as raised:
        load_catalog(knowledge)
    assert {item.code for item in raised.value.issues} == {
        "empty_collection",
        "io",
        "missing_directory",
    }


def test_repository_catalog_is_complete_and_deterministic() -> None:
    catalog = load_catalog(SOURCE)
    assert catalog == load_catalog(SOURCE)
    assert tuple(record.id for record in catalog.patterns) == tuple(
        sorted(record.id for record in catalog.patterns)
    )
    assert tuple(record.id for record in catalog.heuristics) == tuple(
        sorted(record.id for record in catalog.heuristics)
    )
    assert len(catalog.patterns) >= 100
    assert len(catalog.heuristics) >= 25
    minimums = {
        "business_logic": 10,
        "concurrency_timing": 8,
        "data_integrity": 12,
        "date_localization": 8,
        "file_handling": 5,
        "input_validation": 10,
        "integration": 5,
        "permissions_roles": 6,
        "resilience": 8,
        "search_filtering": 8,
        "state_workflow": 12,
        "ui_accessibility": 8,
    }
    actual = Counter(pattern.category for pattern in catalog.patterns)
    assert all(actual[category] >= count for category, count in minimums.items())


def test_retired_ids_are_recorded_readable_and_never_offered(tmp_path):
    root = Path(__file__).resolve().parents[3] / "knowledge"
    lifecycle = (root / "README.md").read_text(encoding="utf-8").split("### Retired")[1]
    recorded = set(re.findall(r"^\| `([A-Z]+-\d+)` \|", lifecycle, re.MULTILINE))
    assert recorded == {"HEUR-021", "HEUR-024", "UNIV-021"}
    engine = Retrieval(root, tmp_path / "k.db")
    engine.build_index()
    kept = {key for key, item in engine.entries.items() if item.status == "deprecated"}
    in_use = {
        key for key, item in engine.entries.items() if item.status == "active"
    } | {
        rule.id
        for domain in engine.catalog.domains
        for capability in domain.capabilities
        for rule in capability.rules
    }
    assert kept <= recorded and not recorded & in_use
    for key in kept:
        found = engine.search_heuristics(Query(text=engine.entries[key].name, limit=50))
        assert key not in {item.id for item in found.results}
