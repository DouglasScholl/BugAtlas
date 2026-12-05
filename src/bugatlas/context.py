"""Public query contracts and deterministic normalization."""

import re
import unicodedata
from difflib import get_close_matches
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
        "record_list": "data_table",
        "records_table": "data_table",
        "product_catalog": "data_table",
        "catalog_table": "data_table",
        "product_list": "data_table",
        "product_grid": "data_table",
        "order_table": "data_table",
        "checkout_form": "form",
        "search_box": "search_field",
        "search_bar": "search_field",
        "checkout": "workflow",
        "cart": "shopping_cart",
        "basket": "shopping_cart",
        "shopping_basket": "shopping_cart",
        "admin_settings": "settings_page",
        "settings_form": "form",
        "admin_dashboard": "dashboard",
        "analytics_dashboard": "dashboard",
        "forms": "form",
        "paging": "pagination",
    },
    "operations": {
        "edit": "update",
        "edits": "update",
        "submission": "submit",
        "place_order": "submit",
        "submit_order": "submit",
        "filter_products": "filter",
        "search_products": "search",
        "create_record": "create",
    },
    "conditions": {
        "dependent_fields": "dependent_values",
        "stale_cart": "stale_state",
        "empty_catalog": "empty_data",
        "time_zone_variation": "timezone_variation",
    },
    "domains": {
        "online_store": "ecommerce",
        "online_shopping": "ecommerce",
        "generic_web_application": "generic_web",
        "inventory_management": "inventory",
        "customer_support": "helpdesk",
        "customer_management": "crm",
        "warehouse": "inventory",
    },
}
DIMENSIONS = ("components", "operations", "conditions", "domains", "categories", "tags")
AMBIGUOUS_SUGGESTIONS: dict[tuple[str, str], tuple[str, ...]] = {
    ("operations", "add_to_cart"): ("create", "update"),
    ("components", "catalog"): ("data_table", "shopping_cart"),
}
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
                suggestions = (
                    list(AMBIGUOUS_SUGGESTIONS.get((dimension, value), ()))
                    or _suggest(value, (*allowed.keys(), *aliases.values()))
                    if allowed is not None
                    else []
                )
                display = raw if len(raw) <= 80 else raw[:77] + "..."
                issue = (
                    f"{field}: {'ambiguous' if ambiguous else 'unsupported'} value {display!r}"
                    + (f"; try {', '.join(suggestions)}" if suggestions else "")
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


def unrecognized_terms(query: Query, taxonomy: Taxonomy) -> tuple[str, ...]:
    """Return unsupported positive facets so their words can still aid lexical search."""
    values: list[str] = []
    for dimension in DIMENSIONS:
        allowed = getattr(taxonomy, dimension, None)
        if allowed is None:
            continue
        aliases = ALIASES.get(dimension, {})
        for raw in getattr(query, dimension):
            value = slug(raw)
            canonical = aliases.get(value, value)
            if (value in allowed and canonical != value) or canonical not in allowed:
                values.append(raw)
    return tuple(values)


def _suggest(value: str, options: tuple[str, ...] | list[str]) -> list[str]:
    """Suggest only close canonical values; leave ambiguous business terms unresolved."""
    return get_close_matches(
        value,
        sorted(set(options)),
        n=2,
        cutoff=0.84,
    )
