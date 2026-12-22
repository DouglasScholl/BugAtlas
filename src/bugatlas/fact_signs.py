"""Read what a tester's saved facts say happened: a surprise, or all is right.

``knowledge/signs`` lists bilingual *signs* (concepts) with the ways people say them.
This module matches those phrases against saved facts: word by word, inside one
clause, with denial judged where it applies. A sign counts once per fact,
whatever the language. routine-3 uses the signs to stay silent when nothing in the
facts asks for a check; they never choose what to suggest.

Nothing here decides that a defect exists, widens a scope or changes a stored
fact. No model calls, no network, no randomness.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any

from . import reading_terms
from .knowledge.models import Signs

# Surprises a help text can carry: what it leaves unsaid.
_OPEN_SIGNS = frozenset({"open_question", "which_wins"})
# Something that is not there describes a screen as often as it tells a problem.
ABSENCES = frozenset(
    {"absent_after", "no_action", "empty_page", "hidden_rows", "no_next", "no_warning"}
)
GAP = 6  # words a ".." may skip
_LINKERS = frozenset(
    [
        "o",
        "a",
        "os",
        "as",
        "um",
        "uma",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "the",
        "an",
        "my",
        "this",
        "that",
        "these",
        "those",
        "of",
        "seu",
        "sua",
        "seus",
        "suas",
        "its",
        "their",
        "already",
        "ja",
        "so",
        "only",
        "both",
    ]
)
_NUMBER = r"\d[\d.,:/]*"
_CONTRAST = "but|however|although|though|yet|whereas|mas|porem|embora|enquanto|while"
# Contrastive words open the next clause and stay in it.
_CLAUSE = re.compile(
    rf":(?=\s|$)|,(?=\s)|(?<=\w)\s[-\u2013\u2014]\s|(?<=\s)(?=(?:{_CONTRAST})\b)"
)
_TURNS = frozenset(_CONTRAST.split("|"))
_SENTENCE = re.compile(r"[;!?\n]|[.](?=\s|$)")
# "The help text says ...": a stated rule, not something that happened.
_RULE = re.compile(
    r"^(?:\w+ ){0,7}?(?:help|page|guide|policy|terms|screen|notes?|footnote|legend|"
    r"manual|docs|documentation|text|hint|tip|banner|rules?|ajuda|dica|tela|"
    r"regulamento|legenda|aviso|modelo|rodape|regra|documentacao|texto|tabela|"
    r"politica|pagina|site)\b(?: \w+){0,6}? (?:says?|promises?|states?|allows?|lists?|"
    r"diz|dizia|promete|informa|explica|pede|permite|garante|escrito|deixa claro)\b"
)
_CONTRACTIONS = (
    (re.compile(r"\bcannot\b|\bcan['\u2019]?t\b"), "can not"),
    (re.compile(r"\bwon['\u2019]?t\b"), "will not"),
    (
        re.compile(
            r"\b(is|are|was|were|do|does|did|has|have|had|could|should|would)"
            r"n['\u2019]?t\b"
        ),
        r"\1 not",
    ),
    (re.compile(r"['\u2019](?:s|re|ve|ll|m|d)\b"), ""),
    (re.compile(r"\be[- ]mails?\b"), "email"),
    # Colloquial Brazilian forms testers write.
    (re.compile(r"\bpr[ao]s?\b"), "para"),
    (re.compile(r"\bta\b"), "esta"),
    (re.compile(r"\btao\b(?= \w+(?:ndo|ado|ido|ados|idos)\b)"), "estao"),
    (re.compile(r"\btava(m?)\b"), r"estava\1"),
    (re.compile(r"\bnuma?s?\b"), "em um"),
    (re.compile(r"\bso que\b"), "mas"),
)
_PORTUGUESE = frozenset(
    [
        "o",
        "os",
        "um",
        "uma",
        "da",
        "das",
        "dos",
        "em",
        "na",
        "nas",
        "nos",
        "que",
        "com",
        "para",
        "pelo",
        "pela",
        "nao",
        "foi",
        "esta",
        "ao",
        "aos",
        "e",
        "de",
        "do",
        "as",
        "no",
        "se",
        "por",
        "ja",
        "la",
        "mas",
        "mostra",
        "tem",
        "apos",
        "depois",
    ]
)
_ENGLISH = frozenset(
    [
        "the",
        "of",
        "to",
        "in",
        "on",
        "and",
        "is",
        "are",
        "was",
        "were",
        "it",
        "with",
        "for",
        "from",
        "has",
        "have",
        "had",
        "but",
        "not",
        "i",
        "my",
        "after",
        "then",
        "there",
    ]
)
# "There is none of it": everything named later in the clause is denied.
_ABSENT = frozenset(["sem", "without", "nenhum", "nenhuma", "lacks", "none"])
_EXIST = frozenset(
    [
        "existe",
        "existem",
        "ha",
        "tem",
        "possui",
        "oferece",
        "suporta",
        "exist",
        "exists",
        "have",
        "has",
        "offer",
        "offers",
        "support",
        "supports",
        "any",
    ]
)
_NEGATORS = frozenset(["not", "nao", "nunca", "never", "nem", "nor", "neither"])
_STOPS = frozenset(["e", "and", "que", "that", "then", "porque", "because"])
_AFTER = re.compile(
    r"^(?:is|are|was|were|esta|estao|foi)?\s?(?:not|nao) (?:available|shown|offered|"
    r"supported|exists?|existem?|ha|disponive\w+|oferecid\w+)\b"
)
# "The block list" names a place; it does not say that something was blocked. The
# replacements are private words, so that no phrase about blocking matches them.
_LIST_NAMES = (
    (
        re.compile(
            r"\b(?:block(?:ed|ing)?|deny|denied|black)[\s-]?(?:list\b|entry\b|add\b)"
            r"|\blistas? (?:de bloque\w+|de negacao|negra)"
        ),
        "vetolist",
    ),
    (
        re.compile(
            r"\b(?:allow(?:ed)?|white|permit(?:ted)?)[\s-]?(?:list\b|entry\b|add\b)"
            r"|\blistas? (?:de permiss\w+|de permitid\w+|de liberac\w+|branca)"
        ),
        "passlist",
    ),
)


def fold(text: str) -> str:
    """Accent-free lower case with contractions opened, punctuation kept."""
    value = reading_terms.fold(text.replace("\u2019", "'"))
    for pattern, replacement in (*_CONTRACTIONS, *_LIST_NAMES):
        value = pattern.sub(replacement, value)
    return value


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(
        token.rstrip(".,:/") for token in re.findall(rf"{_NUMBER}|[a-z0-9]+", text)
    )


# ------------------------------------------------------------------- phrases


@dataclass(frozen=True)
class _Item:
    """One place in a phrase: alternatives of whole words or prefixes."""

    options: tuple[tuple[str, ...], ...]
    gap: bool = False  # up to GAP words may come before it


def _options(text: str, terms: dict[str, str]) -> tuple[tuple[str, ...], ...]:
    found: list[tuple[str, ...]] = []
    for option in text.split("|"):
        name = re.fullmatch(r"<(\w+)>", option)
        if name and name[1] != "n":
            found.extend(_options(terms[name[1]], terms))
        else:
            found.append(tuple(re.split(r"[_ ]", option)))
    return tuple(dict.fromkeys(found))


def _compile(phrase: str, terms: dict[str, str]) -> list[tuple[_Item, ...]]:
    """A phrase as item sequences, one per combination of optional items."""
    variants: list[list[_Item]] = [[]]
    gap = False
    for raw in phrase.replace("e mail", "email").split():
        if raw == "..":
            gap = True
            continue
        item = _Item(_options(raw.removesuffix("?"), terms), gap)
        gap = False
        extended = [[*variant, item] for variant in variants]
        variants = [*variants, *extended] if raw.endswith("?") else extended
    return [tuple(variant) for variant in variants if variant]


def _word(pattern: str, word: str) -> bool:
    if pattern == "<n>":
        return word[0].isdigit() and word.count(".") < 3  # not a network address
    if pattern.endswith("*"):
        return word.startswith(pattern[:-1])
    return word == pattern


def _match(
    items: Sequence[_Item], words: Sequence[str], start: int
) -> frozenset[int] | None:
    """Indices of the words the phrase itself uses, starting exactly at ``start``."""

    def rest(index: int, at: int, used: tuple[int, ...]) -> tuple[int, ...] | None:
        if index == len(items):
            return used
        item = items[index]
        reach = [at]
        if index:
            if item.gap:
                reach = list(range(at, min(at + GAP, len(words)) + 1))
            else:
                step = at
                while step < len(words) and step - at < 2 and words[step] in _LINKERS:
                    step += 1
                    reach.append(step)
        for position in reach:
            for option in item.options:
                end = position + len(option)
                if end <= len(words) and all(
                    _word(part, words[position + offset])
                    for offset, part in enumerate(option)
                ):
                    found = rest(index + 1, end, (*used, *range(position, end)))
                    if found is not None:
                        return found
        return None

    used = rest(0, start, ())
    return frozenset(used) if used else None


# ------------------------------------------------------------------- readings


@dataclass(frozen=True)
class Hit:
    """One sign seen in one clause, and how the clause tells it."""

    sign: str
    denied: bool = False
    rule: bool = False
    turned: bool = False


@dataclass(frozen=True)
class Clause:
    """Words told together, and how the sentence around them reads."""

    words: tuple[str, ...]
    denied: bool = False  # continues a list that started with a denial
    rule: bool = False  # what a help text or a policy states
    turned: bool = False  # a later "but" in the same fact takes it back
    portuguese: bool = False


# Quoted names of files and templates say what a record is called, not what the
# product does; other quoted text (messages, buttons, labels) is evidence.
_NAMED = re.compile(
    r"(\b(?:named|called|titled|entitled|chamad[oa]s?|intitulad[oa]s?|templates?|"
    r"modelos?|macros?|arquivos?|files?|planilhas?|documentos?|documents?|pastas?|"
    r"folders?)\s+)(?:'[^'\n]{1,80}'|\"[^\"\n]{1,80}\")",
    re.IGNORECASE,
)


def clauses(text: str) -> list[Clause]:
    """The clauses of one fact, in order."""
    found: list[Clause] = []
    every = _tokens(fold(text))
    portuguese = sum(w in _PORTUGUESE for w in every) > sum(
        w in _ENGLISH for w in every
    )
    text = _NAMED.sub(r"\1", text.replace("\u201c", '"').replace("\u201d", '"'))
    for sentence in _SENTENCE.split(fold(text)):
        plain = " ".join(_tokens(sentence))
        stated = _RULE.match(plain)
        rule = stated is not None and not set(stated[0].split()) & _NEGATORS
        denied = False
        for part in _CLAUSE.split(sentence):
            words = _tokens(part)
            if not words:
                continue
            if words[0] in _TURNS:
                rule = False
                found = [replace(clause, turned=True) for clause in found]
            continues = (
                denied
                and len(words) <= 8
                and bool({"or", "nor", "ou", "nem", "and", "e"} & set(words))
            )
            found.append(Clause(words, continues, rule, portuguese=portuguese))
            denied = continues or _absence(words, portuguese) is not None
    return found


def _absence(words: Sequence[str], portuguese: bool) -> int | None:
    """Where a clause starts saying that something does not exist.

    Portuguese "no" is "in the", so the language of the whole fact decides.
    """
    for index, word in enumerate(words):
        following = words[index + 1] if index + 1 < len(words) else ""
        if (
            word in _ABSENT
            or (word == "no" and not portuguese)
            or (word in _NEGATORS and following in _EXIST)
        ):
            return index
    return None


def _denied(clause: Clause, used: frozenset[int]) -> bool:
    """Whether the clause denies the words a phrase used (its own "not" excepted)."""
    if clause.denied:
        return True
    words = clause.words
    first = min(used)
    absent = _absence(words, clause.portuguese)
    if absent is not None and absent < first and absent not in used:
        return not (set(words[absent + 1 : first]) & {"mas", "but"})
    for index in range(first - 1, max(-1, first - 6), -1):
        if words[index] in _STOPS:
            break
        if words[index] in _NEGATORS and index not in used:
            return True
    return bool(_AFTER.match(" ".join(words[max(used) + 1 :][:5])))


class Lexicon:
    """The compiled signs of one catalog."""

    def __init__(self, known: Signs) -> None:
        self.known = known
        self.tension = frozenset(
            name for name, sign in known.signs.items() if sign.tension
        )
        self.calm = frozenset(name for name, sign in known.signs.items() if sign.calm)
        self._exact: dict[str, list[tuple[str, tuple[_Item, ...]]]] = {}
        self._prefix: dict[str, list[tuple[str, str, tuple[_Item, ...]]]] = {}
        self._numbers: list[tuple[str, tuple[_Item, ...]]] = []
        for name, sign in known.signs.items():
            for phrase in sign.phrases:
                for items in _compile(phrase, known.terms):
                    self._index(name, items)
        self.read = lru_cache(maxsize=4096)(self._read)

    def _index(self, name: str, items: tuple[_Item, ...]) -> None:
        for first in dict.fromkeys(option[0] for option in items[0].options):
            head = _Item(tuple(o for o in items[0].options if o[0] == first))
            entry = (head, *items[1:])
            if first == "<n>":
                self._numbers.append((name, entry))
            elif first.endswith("*"):
                self._prefix.setdefault(first[:2], []).append((first[:-1], name, entry))
            else:
                self._exact.setdefault(first, []).append((name, entry))

    def _read(self, text: str) -> tuple[Hit, ...]:
        """Every sign of one fact, affirmed or denied."""
        found: dict[Hit, None] = {}
        for clause in clauses(text):
            words = clause.words
            for start, word in enumerate(words):
                entries = list(self._exact.get(word, ()))
                entries += [
                    (name, items)
                    for prefix, name, items in self._prefix.get(word[:2], ())
                    if word.startswith(prefix)
                ]
                if word[0].isdigit():
                    entries += self._numbers
                for name, items in entries:
                    used = _match(items, words, start)
                    if used is None:
                        continue
                    found.setdefault(
                        Hit(
                            name,
                            name not in _OPEN_SIGNS and _denied(clause, used),
                            clause.rule,
                            clause.turned,
                        )
                    )
        return tuple(found)


@lru_cache(maxsize=8)
def _lexicon(key: str) -> Lexicon:
    return Lexicon(Signs.model_validate_json(key))


_LEXICONS: dict[int, tuple[Signs, Lexicon]] = {}


def lexicon(known: Signs) -> Lexicon:
    """The compiled lexicon of a catalog, built once per loaded catalog."""
    built = _LEXICONS.get(id(known))
    if built is None or built[0] is not known:
        built = (known, _lexicon(known.model_dump_json()))
        if len(_LEXICONS) > 8:
            _LEXICONS.clear()
        _LEXICONS[id(known)] = built
    return built[1]


# --------------------------------------------------------- signs in the values

_ADDRESS = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(/\d{1,2})?(?![\d.])")


def computed_signs(texts: Sequence[str]) -> frozenset[str]:
    """Signs read from the values of several facts, not from their words."""
    networks = []
    for address, prefix in _ADDRESS.findall(" \n ".join(texts)):
        try:
            networks.append(ipaddress.ip_network(address + prefix, strict=False))
        except ValueError:
            continue
    if any(a.overlaps(b) for i, a in enumerate(networks) for b in networks[i + 1 :]):
        return frozenset({"networks_overlap"})
    return frozenset()


def fact_text(record: Any) -> str:
    """What the fact says, without the names of its component and operation."""
    item = record.observation
    parts = [item.subject, item.detail]
    parts += [
        str(part)
        for part in (
            item.value if isinstance(item.value, str) else None,
            item.state,
            item.condition,
        )
        if part
    ]
    kept: list[str] = []
    for part in parts:
        if part and not any(part in other for other in kept):
            kept = [other for other in kept if other not in part]
            kept.append(part)
    return ". ".join(kept)


def domain_text(record: Any) -> str:
    """``fact_text``, saying what a value in it is: 10.1.0.0/16 names a subnet."""
    text = fact_text(record)
    return text + " (subnet)" if re.search(r"\d(?:\.\d+){3}/\d", text) else text


@dataclass
class Facts:
    """The signs of the facts one suggestion may combine."""

    records: tuple[Any, ...]
    texts: dict[str, str]
    hits: dict[str, tuple[Hit, ...]]
    computed: frozenset[str] = field(default_factory=frozenset)

    def counts(self, lex: Lexicon, record: str, hit: Hit) -> bool:
        """Whether a hit is evidence: affirmed, and really seen if it is a surprise."""
        if hit.denied or self._wrong_end(record, hit):
            return False
        if hit.sign not in lex.tension or hit.sign in _OPEN_SIGNS:
            return True
        # A help text describing trouble, or a fact that ends with "and it was
        # right", is not a surprise.
        return not hit.rule and record not in self.calm(lex)

    def calm(self, lex: Lexicon) -> frozenset[str]:
        """Facts that say the thing was checked and is right."""
        return frozenset(
            record
            for record, hits in self.hits.items()
            if any(
                hit.sign in lex.calm
                and not (hit.denied or hit.rule or hit.turned)
                and not self._wrong_end(record, hit)
                for hit in hits
            )
        )

    def _wrong_end(self, record: str, hit: Hit) -> bool:
        """A value that "stayed" is no good end if it is the one that should have
        gone: the new one after a cancel, the old one after anything else."""
        if hit.sign != "persists_right":
            return False
        told = {other.sign for other in self.hits[record] if not other.denied}
        return ("cancel_kept" if "cancel_edit" in told else "value_back") in told

    def surprising(self, lex: Lexicon, records: Iterable[str]) -> set[str]:
        """The surprises and open rules these facts tell."""
        return {
            hit.sign
            for record in records
            for hit in self.hits[record]
            if hit.sign in lex.tension and self.counts(lex, record, hit)
        }

    def closed(self, lex: Lexicon) -> bool:
        """Whether the last word is that it was checked and is right."""
        last = False
        for record in self.records:
            if record.id in self.calm(lex):
                last = True
            elif self.surprising(lex, (record.id,)):
                last = False
        return last

    def affirmed(self, lex: Lexicon) -> frozenset[str]:
        return self.computed | {
            hit.sign
            for record, hits in self.hits.items()
            for hit in hits
            if self.counts(lex, record, hit)
        }


def _linked(a: Any, b: Any, stems: dict[str, frozenset[str]]) -> bool:
    """Facts told together about one surface, or naming the same thing."""
    first, second = a.observation, b.observation
    if first.target != second.target:
        return False
    if first.entity_id and first.entity_id == second.entity_id:
        return True
    if a.created_revision == b.created_revision and first.component == second.component:
        return True
    return bool(stems[a.id] & stems[b.id])


def groups(lex: Lexicon, records: Iterable[Any]) -> list[Facts]:
    """Facts that may be read together, one group per connected set (newest 12)."""
    kept = [
        record
        for record in records
        if record.observation.provenance in {"observed", "stated_requirement"}
        and record.observation.capability_status not in {"absent", "out_of_scope"}
    ][-12:]
    texts = {record.id: fact_text(record) for record in kept}
    stems = {key: reading_terms.stems(text) for key, text in texts.items()}
    pending = list(kept)
    found: list[Facts] = []
    while pending:
        group = [pending.pop(0)]
        grew = True
        while grew:
            grew = False
            for record in list(pending):
                if any(_linked(record, member, stems) for member in group):
                    group.append(record)
                    pending.remove(record)
                    grew = True
        ids = {record.id for record in group}
        ordered = tuple(record for record in kept if record.id in ids)
        found.append(
            Facts(
                ordered,
                {record.id: texts[record.id] for record in ordered},
                {record.id: lex.read(texts[record.id]) for record in ordered},
                computed_signs([texts[record.id] for record in ordered]),
            )
        )
    return found
