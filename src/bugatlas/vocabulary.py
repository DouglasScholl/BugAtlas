"""Deterministic resolution of agent-supplied scope terms.

An agent should not have to memorize the catalog taxonomy. A term resolves, in
order, to a catalog key, an explicit alias, an unambiguous inflection of a
catalog key (``filters`` → ``filter``) or, failing all three, to the agent's
own normalized term. Grants keep their own term: an unknown operation is never
translated into a catalog operation, so a grant is never widened. Vetoes are
also kept verbatim, and conflicts between them and grants are checked with the
restriction lexicon (``remove`` belongs to the ``delete`` family) so that an
unknown veto is preserved, never silently dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import get_close_matches
from typing import Literal

from .context import ALIASES, slug
from .restrictions import OPERATION_LEXICON
from .sessions.references import canonical_term

Resolution = Literal["catalog", "alias", "inflection", "custom"]


@dataclass(frozen=True)
class Term:
    raw: str
    key: str
    resolution: Resolution

    @property
    def custom(self) -> bool:
        return self.resolution == "custom"


def _inflections(name: str) -> tuple[str, ...]:
    forms: list[str] = []
    for suffix, replacement in (
        ("ies", "y"),
        ("es", ""),
        ("s", ""),
        ("ing", ""),
        ("ing", "e"),
        ("ed", ""),
        ("ed", "e"),
        ("d", ""),
    ):
        if name.endswith(suffix) and len(name) > len(suffix) + 2:
            forms.append(name[: -len(suffix)] + replacement)
    return tuple(dict.fromkeys(forms))


def resolve(raw: str, dimension: str, vocabulary: dict[str, str]) -> Term:
    """Resolve one term without guessing between two catalog keys."""
    name = slug(raw)
    alias = ALIASES.get(dimension, {}).get(name)
    if name in vocabulary:
        return Term(raw, name, "catalog")
    if alias is not None and alias in vocabulary:
        return Term(raw, alias, "alias")
    matches = {
        ALIASES.get(dimension, {}).get(form, form)
        for form in _inflections(name)
        if ALIASES.get(dimension, {}).get(form, form) in vocabulary
    }
    if len(matches) == 1:
        return Term(raw, matches.pop(), "inflection")
    key = canonical_term(raw, dimension)
    if key in vocabulary:
        # Only punctuation or accents differed ("read-" → "read").
        return Term(raw, key, "inflection")
    return Term(raw, key, "custom")


def usable(raw: str) -> bool:
    """A term names something: letters or digits remain and it is no wildcard."""
    return bool(re.search(r"[^\W_]", raw)) and not any(c in raw for c in "*?")


def suggestions(raw: str, dimension: str, vocabulary: dict[str, str]) -> list[str]:
    """Close catalog keys, to help the agent refine a custom term (never applied)."""
    name = slug(raw)
    options = sorted({*vocabulary, *ALIASES.get(dimension, {})})
    close = get_close_matches(name, options, n=3, cutoff=0.75)
    words = set(re.findall(r"[a-z0-9]+", name))
    close += [key for key in sorted(vocabulary) if words & set(key.split("_"))]
    return [
        ALIASES.get(dimension, {}).get(item, item) for item in dict.fromkeys(close)
    ][:3]


CONNECTIVES = frozenset(
    {
        "a",
        "ao",
        "aos",
        "as",
        "com",
        "da",
        "das",
        "de",
        "do",
        "dos",
        "e",
        "em",
        "entre",
        "na",
        "nas",
        "no",
        "nos",
        "o",
        "os",
        "ou",
        "para",
        "pela",
        "pelas",
        "pelo",
        "pelos",
        "por",
        "sobre",
        "um",
        "uma",
        "an",
        "and",
        "at",
        "by",
        "for",
        "from",
        "in",
        "into",
        "of",
        "on",
        "or",
        "the",
        "to",
        "with",
    }
)


def words(key: str) -> frozenset[str]:
    return frozenset(part for part in key.split("_") if part)


def families(key: str) -> frozenset[str]:
    """Canonical operation families a key's words name (``remove_user`` → delete)."""
    found = {
        OPERATION_LEXICON[word] for word in words(key) if word in OPERATION_LEXICON
    }
    if key in OPERATION_LEXICON:
        found.add(OPERATION_LEXICON[key])
    return frozenset(found)


def contains(granted: str, vetoed: str) -> bool:
    """A veto covers a granted key when every veto word appears in it."""
    veto = words(vetoed)
    return bool(veto) and veto <= words(granted)


def verbs(key: str) -> frozenset[str]:
    """Words of a key that the restriction lexicon reads as operations."""
    return frozenset(word for word in words(key) if word in OPERATION_LEXICON)


RELATION_KINDS = (
    "shared_data",
    "parent_child",
    "dependent_attribute",
    "derived_calculation",
    "state_dependent_operation",
    "cross_feature_persistence",
    "configuration_dependent",
    "workflow_transfer",
    "business_constraint",
    "operation_sequence",
    "equivalent_paths",
    "related",
)
# Words an agent naturally uses for a relation, mapped to the stored kind.
_RELATION_WORDS: dict[str, str] = {
    **dict.fromkeys(
        (
            "equivalent",
            "equivalence",
            "alternative",
            "alternate",
            "same_result",
            "two_paths",
            "paths",
            "path",
            "route",
            "routes",
            "endpoints",
            "redundant",
        ),
        "equivalent_paths",
    ),
    **dict.fromkeys(
        ("shared", "same", "same_data", "mirror", "mirrors", "duplicate", "copy"),
        "shared_data",
    ),
    **dict.fromkeys(
        ("parent", "child", "children", "belongs", "contains", "hierarchy", "owner"),
        "parent_child",
    ),
    **dict.fromkeys(
        ("depends", "dependency", "dependent", "attribute"), "dependent_attribute"
    ),
    **dict.fromkeys(
        (
            "derived",
            "calculation",
            "calculated",
            "computed",
            "total",
            "sum",
            "formula",
            "aggregate",
            "count",
        ),
        "derived_calculation",
    ),
    **dict.fromkeys(
        ("state", "status", "precondition", "transition", "lifecycle"),
        "state_dependent_operation",
    ),
    **dict.fromkeys(
        ("persistence", "persists", "persisted", "durable", "reload", "saved"),
        "cross_feature_persistence",
    ),
    **dict.fromkeys(
        ("configuration", "config", "setting", "settings", "policy", "toggle"),
        "configuration_dependent",
    ),
    **dict.fromkeys(
        ("workflow", "handoff", "transfer", "flows", "propagates", "sync"),
        "workflow_transfer",
    ),
    **dict.fromkeys(
        ("constraint", "rule", "limit", "validation", "invariant", "business"),
        "business_constraint",
    ),
    **dict.fromkeys(
        ("sequence", "order", "ordering", "then", "after", "before", "followed"),
        "operation_sequence",
    ),
}


def relation_kind(raw: str) -> tuple[str, bool]:
    """Stored kind for an agent's relation word and whether it was reinterpreted.

    Unknown words become ``related``: the link is kept and grounds generic
    comparisons, but no semantic rule is assumed from it.
    """
    name = slug(raw)
    if name in RELATION_KINDS:
        return name, False
    if name in _RELATION_WORDS:
        return _RELATION_WORDS[name], True
    for word in name.split("_"):
        for form in (word, *_inflections(word)):
            if form in _RELATION_WORDS:
                return _RELATION_WORDS[form], True
    return "related", True
