"""Validate record schemas, vocabulary membership, and catalog links."""

from collections.abc import Collection, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from .models import DefectPattern, Heuristic, KnowledgeModel, Taxonomy
from .parsing import ParseError, parse_yaml


@dataclass(frozen=True, order=True)
class CatalogIssue:
    file: str
    field: str
    code: str
    message: str


def read_record[Model: KnowledgeModel](
    path: Path, model: type[Model], issues: list[CatalogIssue]
) -> Model | None:
    try:
        return model.model_validate(parse_yaml(path))
    except ValidationError as error:
        for detail in error.errors(
            include_input=False, include_url=False, include_context=False
        ):
            field = ".".join(map(str, detail["loc"]))
            code = (
                "unsupported_schema_version"
                if field == "schema_version" and detail["type"] == "literal_error"
                else detail["type"]
            )
            issues.append(CatalogIssue(path.as_posix(), field, code, detail["msg"]))
    except ParseError as error:
        issues.append(CatalogIssue(path.as_posix(), error.field, "yaml", str(error)))
    except OSError as error:
        issues.append(
            CatalogIssue(
                path.as_posix(), "", "io", error.strerror or "cannot read file"
            )
        )
    return None


def check_values(
    path: str,
    field: str,
    values: Iterable[str],
    allowed: Collection[str] | None,
    unknown_code: str = "unknown_taxonomy_value",
) -> Iterator[CatalogIssue]:
    seen: set[str] = set()
    for index, value in enumerate(values):
        location = f"{field}.{index}"
        if value in seen:
            yield CatalogIssue(
                path, location, "duplicate_value", f"repeated value {value!r}"
            )
        if allowed is not None and value not in allowed:
            yield CatalogIssue(path, location, unknown_code, f"unknown value {value!r}")
        seen.add(value)


def check_taxonomy(path: str, taxonomy: Taxonomy) -> Iterator[CatalogIssue]:
    used = {"COMB", "HEUR"}
    for key, category in sorted(taxonomy.categories.items()):
        if category.prefix in used:
            yield CatalogIssue(
                path,
                f"categories.{key}.prefix",
                "duplicate_prefix",
                f"prefix {category.prefix!r} is reserved or already in use",
            )
        used.add(category.prefix)


def check_pattern(
    path: str,
    pattern: DefectPattern,
    taxonomy: Taxonomy | None,
    pattern_ids: Collection[str],
    heuristic_ids: Collection[str],
) -> Iterator[CatalogIssue]:
    app = pattern.applicability
    if taxonomy:
        if app.direct is not None:
            yield from check_values(
                path,
                "applicability.direct.component",
                (app.direct.component,),
                taxonomy.components,
            )
            yield from check_values(
                path,
                "applicability.direct.operations",
                app.direct.operations,
                taxonomy.operations,
            )
        category = taxonomy.categories.get(pattern.category)
        if category is None:
            yield CatalogIssue(
                path,
                "category",
                "unknown_taxonomy_value",
                f"unknown value {pattern.category!r}",
            )
        elif pattern.id.split("-")[0] != category.prefix:
            yield CatalogIssue(
                path, "id", "category_prefix", f"expected {category.prefix}- prefix"
            )
        yield from check_values(
            path,
            "secondary_categories",
            pattern.secondary_categories,
            taxonomy.categories,
        )
        yield from check_values(
            path, "applicability.components", app.components, taxonomy.components
        )
        yield from check_values(
            path, "applicability.operations", app.operations, taxonomy.operations
        )
        yield from check_values(
            path, "applicability.conditions", app.conditions, taxonomy.conditions
        )
        yield from check_values(
            path, "applicability.domains", app.domains, taxonomy.domains
        )
        yield from check_values(
            path, "references", pattern.references, taxonomy.references
        )
    if pattern.category in pattern.secondary_categories:
        yield CatalogIssue(
            path, "secondary_categories", "self_category", "includes primary category"
        )
    yield from check_values(path, "tags", pattern.tags, None)
    yield from check_values(
        path,
        "related_patterns",
        pattern.related_patterns,
        pattern_ids,
        "missing_pattern",
    )
    yield from check_values(
        path,
        "related_heuristics",
        pattern.related_heuristics,
        heuristic_ids,
        "missing_heuristic",
    )
    if pattern.id in pattern.related_patterns:
        yield CatalogIssue(
            path, "related_patterns", "self_reference", "pattern links to itself"
        )


def check_heuristic(
    path: str, heuristic: Heuristic, taxonomy: Taxonomy
) -> Iterator[CatalogIssue]:
    yield from check_values(
        path,
        "compatible_categories",
        heuristic.compatible_categories,
        taxonomy.categories,
    )
    yield from check_values(
        path, "components", heuristic.components, taxonomy.components
    )
    yield from check_values(
        path, "operations", heuristic.operations, taxonomy.operations
    )
    yield from check_values(
        path, "references", heuristic.references, taxonomy.references
    )
