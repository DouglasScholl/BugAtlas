"""Shared domain and context gates for retrieval and session planning.

A missing or unrecognized domain is not permission to recommend specialized
knowledge. Specialized entries stay available when the query names a compatible
domain or when observed text carries a distinctive fact for that mechanism.
Transversal ``generic_web`` knowledge remains reachable without a domain.
"""

from __future__ import annotations

from collections.abc import Iterable

from .context import ALIASES, DIMENSIONS, Facets, Query, slug, tokens
from .knowledge.models import DefectPattern, Heuristic, Taxonomy

UNIVERSAL_DOMAINS = frozenset({"generic_web"})

# Words that describe an ordinary exploration and do not, by themselves,
# identify a failure mechanism.
GENERIC_TOKENS = frozenset(
    {
        "a",
        "about",
        "admin",
        "administrative",
        "an",
        "and",
        "app",
        "application",
        "cancel",
        "change",
        "check",
        "configuration",
        "explore",
        "for",
        "form",
        "from",
        "in",
        "list",
        "look",
        "of",
        "on",
        "or",
        "page",
        "pending",
        "policy",
        "product",
        "read",
        "record",
        "records",
        "rule",
        "rules",
        "screen",
        "settings",
        "system",
        "test",
        "the",
        "this",
        "to",
        "with",
        "workflow",
        "order",
        "editor",
        "current",
        "present",
        "version",
        "display",
        "after",
        "rather",
        "than",
        "using",
        "default",
        "amount",
        "effective",
        "previously",
        "finalized",
        "changes",
        "editing",
        "filter",
        "query",
        "result",
        "results",
        "value",
        "values",
        "field",
        "fields",
        "item",
        "items",
        "state",
        "status",
        "action",
        "actions",
        # Generic names for the target itself, and Portuguese counterparts of
        # the ordinary exploration words above.
        "site",
        "web",
        "webpage",
        "website",
        "aplicação",
        "aplicacao",
        "aplicativo",
        "explorar",
        "página",
        "pagina",
        "sistema",
        "tela",
        "testar",
        "teste",
    }
)

SHORT_DISTINCTIVE = frozenset({"cart", "fee", "sku", "tax"})

# Query words that name a commercial capability rather than a generic action.
COMMERCE_QUERY_CUES = frozenset(
    {
        "cart",
        "checkout",
        "discount",
        "invoice",
        "payment",
        "pricing",
        "refund",
        "reversal",
        "settlement",
        "shipping",
        "sku",
        "tax",
    }
)

# Query words that name a locale or language capability.
LOCALE_QUERY_CUES = frozenset(
    {
        "decimal",
        "encoding",
        "language",
        "languages",
        "locale",
        "localized",
        "multilingual",
        "separator",
        "separators",
        "translation",
        "translations",
    }
)

# Single overlapping tokens that identify a mechanism rather than ordinary wording.
MECHANISM_CUES = frozenset(
    {
        "discount",
        "exchange",
        "facet",
        "marginal",
        "pricing",
        "recurrence",
        "refund",
        "reprices",
        "reversal",
        "rounding",
        "settlement",
        "timezone",
        "utc",
    }
)

# Domain-intelligence ids that correspond to retrieval taxonomy domains.
TAXONOMY_DOMAINS = {
    "content_documents": ("document_management",),
    "crm": ("crm",),
    "crm_erp": ("crm", "erp"),
    "document_management": ("document_management",),
    "ecommerce": ("ecommerce",),
    "erp": ("erp",),
    "generic_web": ("generic_web",),
    "helpdesk": ("helpdesk",),
    "inventory": ("inventory",),
    "saas": ("saas",),
    "scheduling": ("scheduling",),
}

Entry = DefectPattern | Heuristic


def unresolved_domains(query: Query, taxonomy: Taxonomy) -> tuple[str, ...]:
    """Return declared domain words that the retrieval taxonomy does not know.

    Supported aliases resolve exactly as :func:`bugatlas.context.normalize`
    resolves them, so ``online_store`` is not reported as unknown when it is
    searched as ``ecommerce``.
    """
    allowed = taxonomy.domains
    aliases = ALIASES.get("domains", {})
    unknown: list[str] = []
    for raw in query.domains:
        value = slug(raw)
        canonical = aliases.get(value, value)
        if value and canonical not in allowed and value not in unknown:
            unknown.append(value)
    return tuple(unknown)


def specialized(domains: Iterable[str]) -> bool:
    values = tuple(domains)
    return bool(values) and not set(values).intersection(UNIVERSAL_DOMAINS)


def distinctive_tokens(text: str) -> frozenset[str]:
    kept: set[str] = set()
    for token in tokens(text):
        if token in GENERIC_TOKENS:
            continue
        if len(token) >= 4 or token in SHORT_DISTINCTIVE:
            kept.add(token)
    return frozenset(kept)


def query_text(query: Query) -> str:
    return " ".join(
        (
            query.text,
            query.application.description,
            query.state,
            *query.observations,
            *query.workflow,
            *query.constraints,
        )
    )


def entry_text(entry: Entry) -> str:
    if isinstance(entry, DefectPattern):
        return " ".join(
            (
                entry.name,
                entry.description,
                entry.failure_mechanism,
                *entry.signals,
                *entry.applicability.applies_when,
                *entry.hypotheses,
            )
        )
    return " ".join(
        (
            entry.name,
            entry.description,
            entry.reasoning_principle,
            *entry.applicability,
            *entry.exploration_questions,
        )
    )


def distinctive_support(query: Query, entry: Entry) -> bool:
    """True when the query names a fact specific to this mechanism."""
    query_tokens = distinctive_tokens(query_text(query))
    overlap = query_tokens & distinctive_tokens(entry_text(entry))
    if len(overlap) >= 2 or overlap & MECHANISM_CUES:
        return True
    domains = getattr(getattr(entry, "applicability", None), "domains", ())
    return bool(query_tokens & COMMERCE_QUERY_CUES and "ecommerce" in domains)


def locale_blocks(query: Query, entry: Entry) -> bool:
    """Locale-specific entries need a locale fact, not only a generic form."""
    conditions = getattr(getattr(entry, "applicability", None), "conditions", ())
    if "locale_variation" not in conditions:
        return False
    if "locale_variation" in query.conditions:
        return False
    return not locale_cue(query_text(query))


def locale_cue(text: str) -> bool:
    """Whether any word of ``text`` names a locale, language or translation.

    Every word counts (not only the first distinctive tokens), accents are
    folded, and Portuguese words are read through their catalog concepts, so
    "versões em português e inglês" is a locale fact like "translations".
    """
    from . import reading_terms  # local import: reading_terms imports this module

    found = set(reading_terms.words(text))
    found.update(reading_terms.expand(text).split())
    return bool(found & LOCALE_QUERY_CUES)


# Capabilities that some specialized entries presume. Without evidence that
# the target has the capability, such an entry describes a product the agent
# has not seen, so it is not offered. Evidence is a normalized operation, a
# capability record observed or documented for the target, or a word whose
# stem names the capability (English and Portuguese).
DECISION_OPERATIONS = frozenset({"approve", "reject"})
# Operations that observe or return to an earlier state; they do not by
# themselves show what an entry investigates.
PASSIVE_OPERATIONS = frozenset({"navigate", "read", "refresh", "restore"})
PRESUMED_CAPABILITY_STEMS: dict[str, tuple[str, ...]] = {
    "decision_workflow": (
        "approv",
        "reapprov",
        "reject",
        "review",
        "decision",
        "decide",
        "signoff",
        "quorum",
        "aprov",
        "reaprov",
        "reprov",
        "rejeit",
        "revisor",
        "revisão",
        "revisao",
        "revisar",
        "decisão",
        "decisao",
        "homolog",
    ),
    "hierarchical_relationships": (
        "parent",
        "child",
        "subtask",
        "subitem",
        "hierarch",
        "nested",
        "pai",
        "filho",
        "filha",
        "subtaref",
        "hierarq",
        "aninhad",
    ),
}
PRESUMED_CAPABILITY_OPERATIONS: dict[str, frozenset[str]] = {
    "decision_workflow": DECISION_OPERATIONS,
}


def presumed_capabilities(entry: Entry) -> tuple[str, ...]:
    """Capabilities this entry presumes the target has.

    A pattern whose only state-changing operations are decisions investigates
    the decision itself. A required capability listed in the registry is
    presumed as declared.
    """
    applicability = getattr(entry, "applicability", None)
    if applicability is None or not hasattr(applicability, "operations"):
        return ()
    presumed: list[str] = []
    operations = set(applicability.operations)
    active = operations - PASSIVE_OPERATIONS
    if active and active <= DECISION_OPERATIONS:
        presumed.append("decision_workflow")
    for capability in applicability.required_capabilities:
        if capability in PRESUMED_CAPABILITY_STEMS and capability not in presumed:
            presumed.append(capability)
    return tuple(presumed)


def capability_supported(
    query: Query, capability: str, operations: Iterable[str] = ()
) -> bool:
    """Whether the query shows the target has ``capability``."""
    if set(operations) & PRESUMED_CAPABILITY_OPERATIONS.get(capability, frozenset()):
        return True
    if any(
        item.capability == capability
        and item.target == query.target
        and item.status in {"observed", "documented"}
        for item in query.capability_evidence
    ):
        return True
    from . import reading_terms  # local import: reading_terms imports this module

    # Every word of the query and its readings, accent-folded: the first 32
    # tokens alone would drop the readings after a long objective.
    stems = tuple(
        reading_terms.fold(stem)
        for stem in PRESUMED_CAPABILITY_STEMS.get(capability, ())
    )
    return any(
        token.startswith(stem)
        for token in set(reading_terms.words(query_text(query)))
        for stem in stems
    )


def presumption_blocks(
    query: Query, entry: Entry, operations: Iterable[str] = ()
) -> bool:
    """True when the entry presumes a capability the query does not show.

    ``operations`` are the query's normalized operations.
    """
    wanted = tuple(operations)
    return any(
        not capability_supported(query, capability, wanted)
        for capability in presumed_capabilities(entry)
    )


def domain_blocks(
    query: Query,
    entry: Entry,
    wanted_domains: Iterable[str],
    available_domains: Iterable[str],
    taxonomy: Taxonomy,
) -> bool:
    """Whether a specialized entry is incompatible with the query domain context."""
    available = tuple(available_domains)
    if not specialized(available):
        return False
    wanted = tuple(wanted_domains)
    if wanted:
        return not set(wanted).intersection(available)
    # Absent domain, or only unrecognized domain words: require a distinctive fact.
    if unresolved_domains(query, taxonomy) or not query.domains:
        return not distinctive_support(query, entry)
    return False


def insufficient_query(
    query: Query, facets: Facets, known_tags: Iterable[str] | None = None
) -> bool:
    """True when the query has no usable facet and no distinctive wording.

    ``facets`` are the normalized positive facets returned by
    :func:`bugatlas.context.normalize`: every retrieval dimension, tags
    included, after aliases are applied and unsupported values are dropped.
    A dropped component, operation, condition, category or tag still counts
    through its own words, judged by the same distinctiveness rule as free
    text. Dropped domain words do not: an unknown business name does not
    identify a failure mechanism. The taxonomy does not list tags, so when
    ``known_tags`` is given only tags declared by some catalog entry count as
    a facet; other tag words count through their own words.
    """
    usable = dict(facets)
    if known_tags is not None:
        known = frozenset(known_tags)
        usable["tags"] = tuple(tag for tag in facets.get("tags", ()) if tag in known)
    if any(usable.get(dimension) for dimension in DIMENSIONS):
        return False
    dropped = " ".join(
        raw
        for dimension in DIMENSIONS
        if dimension != "domains"
        for raw in getattr(query, dimension)
    )
    return not distinctive_tokens(f"{query_text(query)} {dropped}")


def taxonomy_domains(domain_ids: Iterable[str]) -> tuple[str, ...]:
    mapped: list[str] = []
    for domain_id in domain_ids:
        for item in TAXONOMY_DOMAINS.get(domain_id, ()):
            if item not in mapped:
                mapped.append(item)
    return tuple(mapped)
