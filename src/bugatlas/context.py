"""Public query contracts and deterministic normalization."""

import re
import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .knowledge.models import Taxonomy

Mode = Literal["structured", "lexical", "hybrid"]
Detail = Literal["compact", "detailed"]
Kind = Literal["pattern", "heuristic"]
Facets = dict[str, tuple[str, ...]]
ALIASES: dict[str, dict[str, str]] = {
    "components": {
        "select": "dropdown",
        "table": "data_table",
        "tables": "data_table",
        "forms": "form",
        "paging": "pagination",
    },
    "operations": {"edit": "update", "edits": "update", "submission": "submit"},
    "conditions": {"dependent_fields": "dependent_values"},
}
DIMENSIONS = ("components", "operations", "conditions", "domains", "categories", "tags")
ShortText = Annotated[str, Field(max_length=1000)]
Values = Annotated[tuple[ShortText, ...], Field(max_length=40)]


class SearchInputError(ValueError):
    """The supplied retrieval input cannot safely be applied."""


class Application(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    description: ShortText = ""


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = "1.0"
    application: Application = Field(default_factory=Application)
    domains: Values = ()
    components: Values = ()
    operations: Values = ()
    conditions: Values = ()
    categories: Values = ()
    tags: Values = ()
    workflow: Values = ()
    state: ShortText = ""
    constraints: Values = ()
    observations: Values = ()
    excluded_components: Values = ()
    excluded_operations: Values = ()
    risk: Literal["low", "medium", "high", "critical"] | None = None
    investigated: Values = ()
    text: ShortText = ""
    limit: int = Field(default=10, ge=1, le=50, strict=True)
    mode: Mode = "hybrid"
    detail: Detail = "compact"
    diversify: bool = True
    origins: dict[str, Literal["observed", "specified", "inferred", "unknown"]] = Field(
        default_factory=dict
    )


def clean(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def slug(value: str) -> str:
    return re.sub(r"[\s-]+", "_", clean(value))


def tokens(value: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(re.findall(r"[^\W_]+", clean(value))))[:32]


def normalize(
    query: Query, taxonomy: Taxonomy
) -> tuple[Facets, Facets, tuple[str, ...]]:
    diagnostics: list[str] = []
    facets: Facets = {}
    exclusions: Facets = {}
    for field in (*DIMENSIONS, "excluded_components", "excluded_operations"):
        dimension = field.removeprefix("excluded_")
        is_exclusion = field != dimension
        allowed = getattr(taxonomy, dimension, None)
        aliases = ALIASES.get(dimension, {})
        resolved: set[str] = set()
        for raw in getattr(query, field):
            value = slug(raw)
            alias = aliases.get(value)
            ambiguous = (
                alias is not None and value in (allowed or {}) and alias != value
            )
            canonical = alias or value
            if (
                ambiguous
                or not canonical
                or (allowed is not None and canonical not in allowed)
            ):
                issue = (
                    f"{field}: {'ambiguous' if ambiguous else 'unknown'} value {raw!r}"
                )
                if is_exclusion:
                    raise SearchInputError(issue)
                diagnostics.append(issue)
            else:
                resolved.add(canonical)
        if query.origins.get(field) != "unknown" or is_exclusion:
            (exclusions if is_exclusion else facets)[dimension] = tuple(
                sorted(resolved)
            )
    for dimension, excluded in exclusions.items():
        overlap = set(excluded).intersection(facets.get(dimension, ()))
        if overlap:
            diagnostics.append(
                f"{dimension}: exclusion takes precedence for {', '.join(sorted(overlap))}"
            )
            facets[dimension] = tuple(v for v in facets[dimension] if v not in overlap)
    return facets, exclusions, tuple(sorted(set(diagnostics)))
