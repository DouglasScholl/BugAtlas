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
    "shouldn t",
    "shouldnt",
    "mustn t",
    "mustnt",
    "may not",
    "not permitted",
    "refrain",
    "off limits",
    "offlimits",
    "stay away",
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
    "evitar",
    "menos",
    "nem",
    "nenhum",
    "nenhuma",
)
# Cues that give an order. "Without", "cannot" or "should not" often describe
# what the product does ("deleted tags should not appear").
COMMAND_CUES = frozenset(
    (
        "do not",
        "don t",
        "dont",
        "must not",
        "refrain",
        "off limits",
        "never",
        "forbidden",
        "prohibited",
        "avoid",
        "nao",
        "nunca",
        "jamais",
        "proibido",
        "proibida",
        "vedado",
        "vedada",
        "evite",
        "evitar",
    )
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
            "purge",
            "purging",
            "wipe",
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


_ENGLISH_MARKERS = frozenset(
    {
        "the",
        "a",
        "an",
        "to",
        "of",
        "and",
        "or",
        "is",
        "are",
        "be",
        "do",
        "not",
        "that",
        "with",
        "for",
    }
)


def is_english(text: str) -> bool:
    """Lexical language hint used only to read "so" as English, not "só"."""
    return bool(set(words(text)) & _ENGLISH_MARKERS) and not is_portuguese(text)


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


def _classify(clause: str, portuguese: bool, english: bool) -> list[Phrase]:
    """Every restriction reading of a clause; a mixed clause is checked both ways."""
    folded = fold(clause)
    found: list[Phrase] = []
    cue = _cue(folded, _PROHIBITIVE) or _english_no(folded, portuguese)
    if cue is not None:
        found.append(Phrase(clause, "prohibitive", cue))
    # "so" is Portuguese "só" unless the statement reads as English.
    limit = _cue(folded, tuple(c for c in _LIMITING if c != "so" or not english))
    if limit is not None:
        found.append(Phrase(clause, "limiting", limit))
    return found


# A conjunction followed by another cue starts a separate restriction:
# "Nao exclua faturas e nao use o e-mail" holds two clauses.
_NEXT_CUE = r"n[aã]o|nunca|jamais|do not|don't|never|must not|should not|cannot|without|sem|exceto|except"
_CONJOINED = re.compile(
    rf"\s+(?:e|ou|and|or|nor|but|mas)\s+(?=(?:{_NEXT_CUE})\b)", re.IGNORECASE
)
# English "and no Admin area" also starts a clause; Portuguese "e no" means "and in the".
_CONJOINED_EN = re.compile(
    rf"\s+(?:and|or|nor|but)\s+(?=(?:{_NEXT_CUE}|no)\b)", re.IGNORECASE
)
# "nem" (nor) starts a new prohibition and stays as its cue.
_NEM = re.compile(r"\s+(?=nem\b)", re.IGNORECASE)
# A comma before another cue starts a new clause: "Never delete, only Drafts".
_COMMA_CUE = re.compile(
    rf",\s*(?=(?:{_NEXT_CUE}|only|solely|apenas|somente|s[oó]|nem)\b)",
    re.IGNORECASE,
)
_COMMA_CUE_EN = re.compile(rf",\s*(?=(?:{_NEXT_CUE}|only|solely|no)\b)", re.IGNORECASE)


def detect(statement: str) -> tuple[Phrase, ...]:
    """Split a statement into clauses and return those with restriction cues."""
    found: list[Phrase] = []
    portuguese = is_portuguese(statement)
    english = is_english(statement)
    conjoined = _CONJOINED if portuguese else _CONJOINED_EN
    comma = _COMMA_CUE if not english else _COMMA_CUE_EN
    # Commas split only before another cue: "Do not delete, export or import"
    # stays one clause, "Never delete anything, only Drafts" becomes two.
    for sentence in re.split(r"[.;:!?\n]+", statement):
        for part in comma.split(sentence):
            for segment in conjoined.split(part):
                for raw in _NEM.split(segment):
                    clause = raw.strip(" ,")
                    if clause:
                        found.extend(_classify(clause, portuguese, english))
    return tuple(found)


def _forms(word: str) -> tuple[str, ...]:
    """The word and its likely base forms (deleted -> delete, purging -> purge)."""
    forms = [word]
    if word.endswith("s") and len(word) > 3:
        forms.append(word[:-1])
    if word.endswith("ed") and len(word) > 4:
        forms += [word[:-1], word[:-2]]
    if word.endswith("ing") and len(word) > 5:
        forms += [word[:-3], word[:-3] + "e"]
    return tuple(forms)


def lexicon(word: str) -> str | None:
    return next(
        (OPERATION_LEXICON[form] for form in _forms(word) if form in OPERATION_LEXICON),
        None,
    )


def operation_terms(text: str) -> set[str]:
    """Canonical operation keys named by lexicon words in a restriction."""
    return {term for word in words(text) if (term := lexicon(word))}


def content_words(text: str) -> set[str]:
    return {
        word
        for word in words(text)
        if word not in _STOP
        and word not in _CUE_WORDS
        and lexicon(word) is None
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


@dataclass
class AllowedScope:
    """Canonical terms of the requested structured scope."""

    operations: frozenset[str]
    target_labels: dict[str, str]  # folded label -> canonical target id
    targets: frozenset[str]
    components: frozenset[str] = frozenset()
    conditions: frozenset[str] = frozenset()
    # Original component and condition labels, before alias canonicalization.
    # "product catalog" becomes data_table; the words used in the request stay
    # here so a prohibition can still be compared with what the operator named.
    surface_labels: frozenset[str] = frozenset()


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
    """Naive folding shared by both sides of every comparison.

    Plurals and -ed/-ing endings fold together: delete, deletes, deleted and
    deleting all become ``delet``.
    """
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    if len(word) > 5 and word.endswith("ing"):
        word = word[:-3]
    elif len(word) > 4 and word.endswith("ed"):
        word = word[:-2]
    if len(word) > 3 and word.endswith("e"):
        word = word[:-1]
    return word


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
    for candidate in (folded, folded.replace(" ", ""), *parts):
        if (term_meaning := lexicon(candidate)) is not None:
            found.add(term_meaning)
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


def _known_words(scope: AllowedScope) -> set[str]:
    return {
        stem(word)
        for term in (
            *scope.target_labels,
            *scope.components,
            *scope.conditions,
            *scope.operations,
        )
        for word in fold(term.replace("_", " ")).split()
    }


def _check_limiting(
    phrase: Phrase, declarations: list[Declaration], scope: AllowedScope
) -> tuple[str, str] | None:
    named = operation_terms(phrase.text)
    targets = _mentioned_targets(phrase.text, scope)
    components = {term for term in scope.components if names(phrase.text, term)}
    if named:
        limit = set(READ_ONLY_OPERATIONS) | named if "read" in named else set(named)
        # Every action a compound key names must fit the limit:
        # "Only read" leaves read_and_delete outside.
        outside = sorted(
            op
            for op in scope.operations
            if not meanings(op) & limit or (meanings(op) - {op}) - limit
        )
        if outside:
            return (
                "restriction_conflict",
                "This restriction limits the operations, but the structured scope also allows "
                + ", ".join(outside[:6])
                + ". Remove them or ask the authorizing person.",
            )
    if targets and scope.targets - targets:
        return (
            "restriction_conflict",
            "This restriction limits the targets, but the structured scope lists other targets. Remove them or ask the authorizing person.",
        )
    if components and scope.components - components:
        return (
            "restriction_conflict",
            "This restriction limits the components, but the structured scope allows "
            + ", ".join(sorted(scope.components - components)[:6])
            + ". Remove them or ask the authorizing person.",
        )
    if named:
        return None
    if targets or components:
        extra = (
            {stem(word) for word in content_words(phrase.text)}
            - _known_words(scope)
            - {stem(word) for word in _GENERIC}
        )
        if not extra:
            return None
        # "Only Drafts with sandbox accounts" carries a second, unrepresented limit.
    # An unrelated exclusion never proves that a limit is represented.
    return (
        "restriction_unverifiable",
        "BugAtlas cannot relate this limit to the operations, targets or components of the structured scope. Ask the authorizing person to restate it as allowed targets and operations.",
    )


# Stop words that are verbs: inside a clause naming a target they may prohibit more.
_STOP_VERBS = frozenset({"use", "usar", "faca", "fazer", "test", "teste", "testar"})
# Access verbs that do not name a catalog operation. "consulta" stays in the
# operation lexicon as read; these forms do not, so they must not count as a
# second object ("não consulte o catálogo de defeitos").
_ACCESS_STEMS = frozenset(
    stem(word)
    for word in (
        "consult",
        "consults",
        "consulted",
        "consulting",
        "consultar",
        "consulte",
        "consultem",
        "consultou",
        "consultando",
    )
)
# Auxiliary words that never carry what a restriction prohibits.
_FILLER = frozenset(
    {
        "be",
        "been",
        "is",
        "are",
        "was",
        "were",
        "all",
        "please",
        "you",
        "must",
        "ser",
        "sejam",
        "seja",
        "pode",
        "podem",
        "voce",
    }
)


def _is_object(text: str, label: str) -> bool:
    """The target is the named operation's object or the clause's subject.

    "Do not delete invoices" and "Invoices must not be deleted" qualify;
    "Never delete or open the Billing page" does not.
    """
    tokens = [word for word in words(text) if word not in _STOP]
    target = label.split()
    for index in range(len(tokens) - len(target) + 1):
        if tokens[index : index + len(target)] != target:
            continue
        before = tokens[index - 1] if index else None
        after = (
            tokens[index + len(target)] if index + len(target) < len(tokens) else None
        )
        if before is not None and lexicon(before) is not None:
            return True
        if (before is None or before in _CUE_WORDS) and after in _CUE_WORDS:
            return True
    return False


def _declared_words(
    declarations: Iterable[Declaration], operations: frozenset[str] | None = None
) -> set[str]:
    """Words of declared exclusions.

    With ``operations`` set, an excluded operation counts only if the scope
    allows it: excluding an operation the scope never grants ("browse") narrows
    nothing and cannot represent a prohibition of an allowed target.
    """
    return {
        stem(word)
        for item in declarations
        for term in (
            *(
                op
                for op in item.excluded_operations
                if operations is None or op in operations
            ),
            *item.excluded_targets,
            *item.excluded_conditions,
        )
        for word in fold(term.replace("_", " ")).split()
    }


def _content_stems(term: str) -> set[str]:
    """Identifying stems of a surface label, without generic nouns."""
    generic = {stem(word) for word in _GENERIC}
    return {
        stemmed
        for word in fold(term.replace("_", " ")).split()
        if len(word) > 2 and (stemmed := stem(word)) not in generic
    }


# A second object is not a qualifier of the first. "catalogs or invoices" and
# "catalogs, invoices" each prohibit catalogs; "invoices" does not distinguish
# that catalog from an allowed "inventory catalog".
_OBJECT_SPLIT = re.compile(r"[,;]|\s+(?:and|or|nor|ou|e|nem)\s+", re.IGNORECASE)


def _object_subjects(text: str) -> list[tuple[str, set[str]]]:
    """Each coordinated object in a prohibition, with its identifying stems."""
    generic = {stem(word) for word in _GENERIC}
    found: list[tuple[str, set[str]]] = []
    for raw in _OBJECT_SPLIT.split(text):
        piece = raw.strip()
        if not piece:
            continue
        subject = {
            stemmed
            for word in content_words(piece)
            if (stemmed := stem(word)) not in generic
        }
        if subject:
            found.append((piece, subject))
    return found


def _names_qualified_surface(text: str, term: str, subject: set[str]) -> bool:
    """Whether a prohibition names this surface, not a different qualified object.

    The full label always matches. A shared head noun does not: "catálogo de
    defeitos" is not "catálogo de produtos". A shorter name with no qualifier
    of its own still matches ("o catálogo" against "catálogo de produtos").
    """
    if names(text, term):
        return True
    words = _content_stems(term)
    if not words & subject:
        return False
    missing = words - subject
    extra = (subject - words) - _ACCESS_STEMS
    return not (missing and extra)


def _matched_surfaces(text: str, scope: AllowedScope, subject: set[str]) -> list[str]:
    matched: list[str] = []
    seen: set[str] = set()
    for term in (*scope.components, *scope.conditions, *scope.surface_labels):
        key = fold(term.replace("_", " "))
        if not key or key in seen or not _names_qualified_surface(text, term, subject):
            continue
        seen.add(key)
        matched.append(term)
    return sorted(matched)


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
    generic = {stem(word) for word in _GENERIC}
    if named:
        # Named operations are represented explicitly, whether or not the
        # caller listed them; adding an exclusion only narrows the scope. The
        # rest of the clause must not name anything else the scope allows: at
        # most one allowed target as the operation's object. Other words name
        # nothing the allow-list grants, so excluding the operation everywhere
        # is at least as strict as the clause.
        rest = {stem(word) for word in content_words(phrase.text)} - generic
        objects = _mentioned_targets(phrase.text, scope)
        if len(objects) > 1:
            return (
                "restriction_unverifiable",
                "This restriction names an operation and several allowed targets. State one restriction per target, or ask the authorizing person.",
            )
        for label, target_id in scope.target_labels.items():
            if target_id in objects:
                if not _is_object(phrase.text, label):
                    # "Never delete or open the Billing page" also forbids
                    # opening the target, which excluding delete does not cover.
                    return (
                        "restriction_conflict",
                        f"This restriction prohibits more than the named operation on the target {target_id}, which the structured scope allows. Remove the target or ask the authorizing person.",
                    )
                rest -= {stem(word) for word in label.split()}
        if objects:
            # With an allowed target in the clause, every word must be read as
            # the operation, its object, a cue or a declared qualifier. Any other
            # verb ("touch", "open", "opened") may prohibit more than the
            # operation, so the clause cannot be represented by excluding it.
            labels = {
                stem(word)
                for label, target_id in scope.target_labels.items()
                if target_id in objects
                for word in label.split()
            }
            declared = _declared_words(declarations, scope.operations) - generic
            unread = sorted(
                word
                for word in words(phrase.text)
                if (word not in _STOP or word in _STOP_VERBS)
                and word not in _CUE_WORDS
                and word not in _FILLER
                and lexicon(word) is None
                and stem(word) not in labels | declared
            )
            if unread:
                return (
                    "restriction_unverifiable",
                    "This restriction names an allowed target with words other than the prohibited operation ("
                    + ", ".join(unread[:4])
                    + "). State the operation alone, declare exclusions for the rest, or ask the authorizing person.",
                )
        if rest & _known_words(scope):
            return (
                "restriction_conflict",
                "This restriction also names a component, condition or target that the structured scope allows. Remove it from the scope or ask the authorizing person.",
            )
        added |= named - declared_operations
        return None
    subject = {stem(word) for word in content_words(phrase.text)} - generic
    pieces = _object_subjects(phrase.text) or [(phrase.text, subject)]
    allowed: list[str] = []
    seen_surfaces: set[str] = set()
    for piece, piece_subject in pieces:
        for term in _matched_surfaces(piece, scope, piece_subject):
            key = fold(term.replace("_", " "))
            if key in seen_surfaces:
                continue
            seen_surfaces.add(key)
            allowed.append(term)
    allowed_surfaces = sorted(allowed)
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
    declared = _declared_words(declarations, scope.operations if mentioned else None)
    # Every identifying word of the prohibition must be represented; one shared
    # word ("touch", "run") never proves the whole restriction. Consultar and
    # consulte name the act, not a second object, and are not the read operation.
    object_words = subject - _ACCESS_STEMS
    if object_words and object_words <= declared or (subject and subject <= declared):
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
    allowed_meanings = {
        meaning for op in scope.operations for meaning in meanings(op) - {op}
    }
    for item in declarations:
        for term in item.excluded_operations:
            if term in scope.operations:
                continue
            if verb(term) in allowed_verbs or (meanings(term) - {term}) & (
                allowed_meanings | set(scope.operations)
            ):
                # Excluding "purge" leaves "purge_records" or "bulk_purge" allowed.
                return item.text
        for term in item.excluded_targets:
            term_stems = stems(term)
            if (
                any(
                    term_stems < stems(label)
                    or (term_stems == stems(label) and label != fold(term))
                    for label in scope.target_labels
                )
                and fold(term) not in scope.target_labels
            ):
                # Excluding "billing" leaves the target "Billing page" allowed.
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
                "The declared clause is absent from scope.statement. Put that exact clause back into the one-line statement. Do not remove the restriction.",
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
