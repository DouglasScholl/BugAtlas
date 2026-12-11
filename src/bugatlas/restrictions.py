"""Supplemental English/Portuguese restriction checks for routine authorization.

This module never grants authorization. The structured scope is the only
executable policy. The checks below can only reject a start request or add
explicit exclusions that the caller declared, so a missed phrase leaves the
request exactly as strict as its structured scope. Detection is lexical and
incomplete by design; it is not an authorization parser.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

PhraseKind = Literal["prohibitive", "limiting"]

# Cue words that introduce a restriction. Multi-word cues are matched first.
_PROHIBITIVE = (
    "do not",
    "don t",
    "dont",
    "must not",
    "should not",
    "may not",
    "cannot",
    "can t",
    "not allowed",
    "never",
    "without",
    "outside",
    "except",
    "excluding",
    "exclude",
    "excludes",
    "excluded",
    "prohibit",
    "prohibited",
    "forbid",
    "forbidden",
    "avoid",
    "nao",
    "nunca",
    "jamais",
    "sem",
    "exceto",
    "salvo",
    "proibido",
    "proibida",
    "vedado",
    "vedada",
    "evite",
    "nenhum",
    "nenhuma",
)
_LIMITING = (
    "only",
    "solely",
    "exclusively",
    "readonly",
    "restricted to",
    "limited to",
    "apenas",
    "somente",
    "so",
    "exclusivamente",
    "restrito a",
    "restrita a",
    "limitado a",
    "limitada a",
)

# Restriction-language terms mapped to canonical operation keys. Used only to
# detect conflicts or to verify that a declaration names its exclusion; it is
# never used to translate an authorization grant.
OPERATION_LEXICON: dict[str, str] = {
    **{
        word: "delete"
        for word in (
            "delete",
            "deletes",
            "deleting",
            "deletion",
            "remove",
            "removing",
            "removal",
            "erase",
            "excluir",
            "exclua",
            "excluam",
            "exclusao",
            "apagar",
            "apague",
            "remover",
            "remova",
            "deletar",
            "delete",
        )
    },
    **{
        word: "create"
        for word in ("create", "creating", "criar", "crie", "cadastrar", "cadastre")
    },
    **{
        word: "update"
        for word in (
            "update",
            "edit",
            "editing",
            "modify",
            "change",
            "editar",
            "edite",
            "alterar",
            "altere",
            "modificar",
            "modifique",
            "atualizar",
            "atualize",
        )
    },
    **{
        word: "submit"
        for word in (
            "submit",
            "submitting",
            "submeter",
            "submeta",
        )
    },
    **{
        word: "export"
        for word in ("export", "exporting", "exportar", "exporte", "exportacao")
    },
    **{
        word: "import"
        for word in ("import", "importing", "importar", "importe", "importacao")
    },
    **{
        word: "send"
        for word in ("send", "sending", "enviar", "envie", "envio", "envios")
    },
    **{word: "approve" for word in ("approve", "aprovar", "aprove")},
    **{word: "reject" for word in ("reject", "rejeitar", "rejeite", "reprovar")},
    **{word: "cancel" for word in ("cancel", "cancelar", "cancele")},
    **{word: "restore" for word in ("restore", "restaurar", "restaure")},
    **{
        word: "read"
        for word in (
            "read",
            "readonly",
            "view",
            "leitura",
            "ler",
            "visualizar",
            "consulta",
        )
    },
}
READ_ONLY_OPERATIONS = frozenset(
    {"read", "search", "filter", "sort", "navigate", "refresh"}
)
_STOP = frozenset(
    {
        "a",
        "an",
        "the",
        "of",
        "to",
        "in",
        "on",
        "and",
        "or",
        "any",
        "o",
        "os",
        "as",
        "de",
        "da",
        "do",
        "das",
        "dos",
        "e",
        "ou",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "ao",
        "aos",
        "um",
        "uma",
        "use",
        "usar",
        "faca",
        "fazer",
        "test",
        "teste",
        "testar",
    }
)


_CUE_WORDS = frozenset(
    word for cue in (*_PROHIBITIVE, *_LIMITING) for word in cue.split()
)


def fold(value: str) -> str:
    """Lower-case ASCII form with hyphenated words joined (e-mail -> email)."""
    folded = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    folded = re.sub(r"(?<=\w)-(?=\w)", "", folded.casefold())
    return re.sub(r"[^a-z0-9]+", " ", folded).strip()


def words(value: str) -> tuple[str, ...]:
    return tuple(fold(value).split())


def _cue(clause: str, cues: Iterable[str]) -> str | None:
    padded = f" {clause} "
    for cue in sorted(cues, key=len, reverse=True):
        if f" {cue} " in padded:
            return cue
    return None


_PORTUGUESE_MARKERS = frozenset(
    {
        "nao",
        "de",
        "da",
        "das",
        "dos",
        "para",
        "com",
        "que",
        "pode",
        "em",
        "um",
        "uma",
        "na",
        "nas",
        "nos",
        "ao",
        "aos",
        "sem",
        "apenas",
        "somente",
    }
)


def is_portuguese(text: str) -> bool:
    """Lexical language hint: Portuguese function words make "no" an article."""
    return bool(set(words(text)) & _PORTUGUESE_MARKERS)


def _english_no(clause: str, portuguese: bool) -> str | None:
    """Treat "no X" as a prohibition.

    In an English statement any "no <word>" is a cue ("No admin area").
    Portuguese "no" means "in the" ("no ambiente"), so there it is a cue only
    when the next word reads as an action.
    """
    tokens = clause.split()
    if len(tokens) > 1 and tokens[0] == "no":
        # Clause-initial "No X" reads as a prohibition in either language.
        return "no"
    for index, word in enumerate(tokens[:-1]):
        following = tokens[index + 1]
        if word == "no" and (
            not portuguese
            or following in OPERATION_LEXICON
            or following.endswith(("ing", "ion", "ions"))
            or following in {"changes", "emails", "exports", "imports", "payments"}
        ):
            return "no"
    return None


@dataclass(frozen=True)
class Phrase:
    text: str
    kind: PhraseKind
    cue: str


def _classify(clause: str, portuguese: bool) -> Phrase | None:
    folded = fold(clause)
    cue = _cue(folded, _PROHIBITIVE) or _english_no(folded, portuguese)
    if cue is not None:
        return Phrase(clause, "prohibitive", cue)
    cue = _cue(
        folded, _LIMITING if portuguese else tuple(c for c in _LIMITING if c != "so")
    )
    if cue is not None:
        return Phrase(clause, "limiting", cue)
    return None


# A conjunction followed by another cue starts a separate restriction:
# "Nao exclua faturas e nao use o e-mail" holds two clauses.
_CONJOINED = re.compile(
    r"\s+(?:e|ou|and|or|nor|but|mas)\s+(?=(?:n[aã]o|nunca|jamais|do not|don't|never|must not|should not|cannot)\b)",
    re.IGNORECASE,
)


def detect(statement: str) -> tuple[Phrase, ...]:
    """Split a statement into clauses and return those with restriction cues."""
    found: list[Phrase] = []
    portuguese = is_portuguese(statement)
    # Commas do not split: "Do not delete, export or import" is one clause.
    for sentence in re.split(r"[.;:!?\n]+", statement):
        for raw in _CONJOINED.split(sentence):
            clause = raw.strip()
            phrase = _classify(clause, portuguese) if clause else None
            if phrase is not None:
                found.append(phrase)
    return tuple(found)


def operation_terms(text: str) -> set[str]:
    """Canonical operation keys named by lexicon words in a restriction."""
    return {
        OPERATION_LEXICON[word] for word in words(text) if word in OPERATION_LEXICON
    }


def content_words(text: str) -> set[str]:
    return {
        word
        for word in words(text)
        if word not in _STOP
        and word not in _CUE_WORDS
        and word not in OPERATION_LEXICON
        and len(word) > 2
    }


def covers(declared: str, phrase: str) -> bool:
    """A declaration covers a detected clause when it contains its wording."""
    left, right = fold(declared), fold(phrase)
    return bool(left) and right in left


@dataclass(frozen=True)
class Declaration:
    text: str
    excluded_operations: tuple[str, ...]
    excluded_targets: tuple[str, ...]
    excluded_conditions: tuple[str, ...]


@dataclass(frozen=True)
class AllowedScope:
    """Canonical terms of the requested structured scope."""

    operations: frozenset[str]
    target_labels: dict[str, str]  # folded label -> canonical target id
    targets: frozenset[str]
    components: frozenset[str] = frozenset()
    conditions: frozenset[str] = frozenset()


# Verbs and nouns too generic to identify what a restriction prohibits.
_GENERIC = frozenset(
    {
        "touch",
        "run",
        "access",
        "open",
        "use",
        "using",
        "against",
        "anything",
        "everything",
        "thing",
        "things",
        "environment",
        "area",
        "page",
        "screen",
        "section",
        "module",
        "data",
        "value",
        "values",
        "item",
        "items",
        "mexer",
        "mexa",
        "toque",
        "tocar",
        "rodar",
        "rode",
        "acessar",
        "acesse",
        "abrir",
        "abra",
        "contra",
        "nada",
        "ambiente",
        "tela",
        "pagina",
        "secao",
        "modulo",
        "dados",
        "valor",
        "valores",
    }
)


def stem(word: str) -> str:
    """Naive plural folding shared by both sides of every comparison."""
    return (
        word[:-1]
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss")
        else word
    )


def stems(text: str) -> set[str]:
    return {stem(word) for word in words(text.replace("_", " "))}


def meanings(term: str) -> set[str]:
    """A scope term plus the canonical operations its words denote.

    Compound keys count word by word: ``edit_draft`` denotes ``update`` and
    ``delete_user`` denotes ``delete``.
    """
    folded = fold(term.replace("_", " "))
    found = {term}
    parts = folded.split()
    for candidate in (folded, folded.replace(" ", ""), *parts, *map(stem, parts)):
        if candidate in OPERATION_LEXICON:
            found.add(OPERATION_LEXICON[candidate])
    return found


def verb(term: str) -> str:
    """The leading word of an operation key, plural-folded (``purge_records`` -> purge)."""
    parts = fold(term.replace("_", " ")).split()
    return stem(parts[0]) if parts else ""


def names(text: str, term: str) -> bool:
    """The restriction text names the scope term as whole words."""
    phrase = fold(term.replace("_", " "))
    return bool(phrase) and f" {phrase} " in f" {fold(text)} "


@dataclass
class Assessment:
    """Outcome of the supplemental checks; ``problem`` set means reject."""

    phrases: tuple[Phrase, ...]
    added_operations: set[str] = field(default_factory=set)
    problem: tuple[str, str, str] | None = None  # (code, clause, guidance)


def _mentioned_targets(text: str, scope: AllowedScope) -> set[str]:
    folded = f" {fold(text)} "
    return {
        target_id
        for label, target_id in scope.target_labels.items()
        if label and f" {label} " in folded
    }


def _check_limiting(
    phrase: Phrase, declarations: list[Declaration], scope: AllowedScope
) -> tuple[str, str] | None:
    named = operation_terms(phrase.text)
    if named:
        limit = set(READ_ONLY_OPERATIONS) | named if "read" in named else set(named)
        outside = sorted(op for op in scope.operations if not meanings(op) & limit)
        if outside:
            return (
                "restriction_conflict",
                "This restriction limits the operations, but the structured scope also allows "
                + ", ".join(outside[:6])
                + ". Remove them or ask the authorizing person.",
            )
        return None
    targets = _mentioned_targets(phrase.text, scope)
    if targets:
        if scope.targets - targets:
            return (
                "restriction_conflict",
                "This restriction limits the targets, but the structured scope lists other targets. Remove them or ask the authorizing person.",
            )
        known = {
            stem(word)
            for term in (
                *scope.target_labels,
                *scope.components,
                *scope.conditions,
                *scope.operations,
            )
            for word in fold(term.replace("_", " ")).split()
        }
        extra = (
            {stem(word) for word in content_words(phrase.text)}
            - known
            - {stem(word) for word in _GENERIC}
        )
        if not extra:
            return None
        # "Only Drafts with sandbox accounts" carries a second, unrepresented limit.
    # An unrelated exclusion never proves that a limit is represented.
    return (
        "restriction_unverifiable",
        "BugAtlas cannot relate this limit to an operation or target of the structured scope. Ask the authorizing person to restate it as allowed targets and operations.",
    )


def _check_prohibitive(
    phrase: Phrase,
    declarations: list[Declaration],
    scope: AllowedScope,
    canonical_operation: dict[str, str],
    added: set[str],
) -> tuple[str, str] | None:
    named = operation_terms(phrase.text)
    clause = stems(phrase.text)
    conflicting = sorted(
        op
        for op in scope.operations
        if meanings(op) & named or names(phrase.text, op) or verb(op) in clause
    )
    if conflicting:
        return (
            "restriction_conflict",
            "This restriction prohibits "
            + ", ".join(conflicting)
            + ", which the structured scope allows. Remove it from the allowed operations or ask the authorizing person.",
        )
    declared_operations = {
        canonical_operation.get(term, term)
        for item in declarations
        for term in item.excluded_operations
    }
    if named:
        # Named operations are represented explicitly, whether or not the
        # caller listed them; adding an exclusion only narrows the scope.
        added |= named - declared_operations
        return None
    generic = {stem(word) for word in _GENERIC}
    subject = {stem(word) for word in content_words(phrase.text)} - generic
    allowed_surfaces = sorted(
        term
        for term in (*scope.components, *scope.conditions)
        if names(phrase.text, term)
        or {stem(w) for w in fold(term.replace("_", " ")).split()} - generic & subject
    )
    if allowed_surfaces:
        return (
            "restriction_conflict",
            "This restriction prohibits "
            + ", ".join(allowed_surfaces[:6])
            + ", which the structured scope allows. Remove it from the scope or ask the authorizing person.",
        )
    mentioned = False
    for label, target_id in scope.target_labels.items():
        if names(phrase.text, label):
            mentioned = True
            subject -= {stem(word) for word in label.split()}
            if not subject:
                return (
                    "restriction_conflict",
                    f"This restriction prohibits the target {target_id}, which the structured scope allows. Remove the target or ask the authorizing person.",
                )
    declared = {
        stem(word)
        for item in declarations
        for term in (
            *item.excluded_operations,
            *item.excluded_targets,
            *item.excluded_conditions,
        )
        for word in fold(term.replace("_", " ")).split()
    }
    # Every identifying word of the prohibition must be represented; one shared
    # word ("touch", "run") never proves the whole restriction.
    if subject and subject <= declared:
        return None
    return (
        "restriction_unverifiable",
        (
            "This restriction names an allowed target together with words no declared exclusion represents. "
            if mentioned
            else ""
        )
        + "Declare excluded operations, targets or conditions that cover every identifying word of the restriction, or ask the authorizing person.",
    )


def _misplaced(
    declarations: tuple[Declaration, ...], scope: AllowedScope
) -> str | None:
    """An exclusion that names an allowed component or target leaves it allowed."""
    allowed_verbs = {verb(op) for op in scope.operations}
    for item in declarations:
        for term in item.excluded_operations:
            if term not in scope.operations and verb(term) in allowed_verbs:
                # Excluding "purge" leaves "purge_records" allowed.
                return item.text
        for term in (*item.excluded_targets, *item.excluded_conditions):
            folded = fold(term.replace("_", " "))
            if any(
                folded == fold(component.replace("_", " "))
                for component in scope.components
            ):
                return item.text
            if term in item.excluded_conditions and folded in scope.target_labels:
                return item.text
    return None


def assess(
    statement: str,
    declarations: tuple[Declaration, ...],
    scope: AllowedScope,
    canonical_operation: dict[str, str],
) -> Assessment:
    """Check declared restrictions against the statement and structured scope.

    Every clause with a restriction cue must be covered by a declaration whose
    text contains it, and must be representable by the structured scope.
    ``canonical_operation`` maps each declared excluded operation, as written,
    to its canonical key.
    """
    phrases = detect(statement)
    result = Assessment(phrases=phrases)
    folded_statement = fold(statement)
    for item in declarations:
        if fold(item.text) not in folded_statement:
            result.problem = (
                "restriction_not_in_statement",
                item.text,
                "Copy each declared restriction text from scope.statement verbatim.",
            )
            return result
    misplaced = _misplaced(declarations, scope)
    if misplaced is not None:
        result.problem = (
            "restriction_conflict",
            misplaced,
            "An excluded target or condition names an allowed component or target, which would stay allowed. Remove it from the allowed scope or ask the authorizing person.",
        )
        return result
    for phrase in phrases:
        covering = [item for item in declarations if covers(item.text, phrase.text)]
        if not covering:
            result.problem = (
                "restriction_undeclared",
                phrase.text,
                "This statement clause reads as a restriction. Declare it in scope.restrictions with the exclusions that represent it, or ask the authorizing person.",
            )
            return result
        problem = (
            _check_limiting(phrase, covering, scope)
            if phrase.kind == "limiting"
            else _check_prohibitive(
                phrase,
                covering,
                scope,
                canonical_operation,
                result.added_operations,
            )
        )
        if problem is not None:
            result.problem = (problem[0], phrase.text, problem[1])
            return result
    return result
