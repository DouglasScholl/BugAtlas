"""Recognize catalog patterns from what a tester wrote about the screen.

The catalog names mechanisms in English; saved facts name symptoms, often in
Portuguese. ``knowledge/symptoms`` lists bilingual *signs* (concepts) and, for
each pattern, the combinations of signs worth a comparison plus one example of
the notes a tester would save. This module
matches those phrases against saved facts: word by word, inside one clause,
with denial and doubt judged where they apply. A sign counts once per fact,
whatever the language, and two signs never share the same words.

Nothing here decides that a defect exists, widens a scope or changes a stored
fact. No model calls, no network, no randomness.
"""

from __future__ import annotations

import ipaddress
import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any

from . import reading_terms
from .knowledge.catalog import COMPUTED_SIGNS
from .knowledge.models import Recipe, Symptoms

# Surprises a help text can carry: what it leaves unsaid.
_OPEN_SIGNS = frozenset({"open_question", "which_wins"})
# Something that is not there describes a screen as often as it tells a problem.
ABSENCES = frozenset(
    {"absent_after", "no_action", "empty_page", "hidden_rows", "no_next", "no_warning"}
)
GAP = 6  # words a ".." may skip
COMPUTED = COMPUTED_SIGNS
# Computed signs that say the values are right.
COMPUTED_CALM = frozenset({"even_split", "same_counts", "same_order"})
# Computed signs that only describe the values: no surprise by themselves.
COMPUTED_PLAIN = COMPUTED_CALM | {"count_label", "networks_apart", "change_kept"}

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
_DOUBTS = frozenset(
    [
        "maybe",
        "perhaps",
        "possibly",
        "might",
        "unclear",
        "whether",
        "talvez",
        "possivelmente",
        "provavelmente",
        "eventualmente",
        "incerto",
        "unsure",
    ]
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
    """One sign seen in one clause: which words, and how sure the clause is."""

    sign: str
    words: frozenset[tuple[int, int]]  # (clause, word)
    denied: bool = False
    doubtful: bool = False
    rule: bool = False
    turned: bool = False


@dataclass(frozen=True)
class Recognition:
    """A pattern whose combination of signs the facts affirm."""

    pattern_id: str
    signs: tuple[str, ...]
    records: tuple[str, ...]  # facts that carry the signs, strongest first
    doubtful: bool
    tense: bool  # one of the signs is a surprise or an open rule
    score: float
    compare: str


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

    def __init__(self, symptoms: Symptoms) -> None:
        self.symptoms = symptoms
        self.tension = frozenset(
            name for name, sign in symptoms.signs.items() if sign.tension
        )
        self.calm = COMPUTED_CALM | {
            name for name, sign in symptoms.signs.items() if sign.calm
        }
        self._exact: dict[str, list[tuple[str, tuple[_Item, ...]]]] = {}
        self._prefix: dict[str, list[tuple[str, str, tuple[_Item, ...]]]] = {}
        self._numbers: list[tuple[str, tuple[_Item, ...]]] = []
        for name, sign in symptoms.signs.items():
            for phrase in sign.phrases:
                for items in _compile(phrase, symptoms.terms):
                    self._index(name, items)
        self.read = lru_cache(maxsize=4096)(self._read)
        # The signs of each pattern's example, and how rare each sign is in them.
        self.examples = {
            key: self._example(texts) for key, texts in symptoms.examples.items()
        }
        counted = Counter(name for signs in self.examples.values() for name in signs)
        size = len(self.examples) + 1
        self._rarity = {
            name: math.log(size / (count + 0.5)) for name, count in counted.items()
        }
        self._unseen = 0.8 * math.log(size) if size > 1 else 1.0

    def _example(self, texts: Sequence[str]) -> frozenset[str]:
        hits = {str(index): self.read(text) for index, text in enumerate(texts)}
        return Facts((), {}, hits, computed_signs(texts)).affirmed(self)

    def rarity(self, name: str) -> float:
        return self._rarity.get(name, self._unseen)

    def likeness(
        self, pattern_id: str, recipe: Recipe, affirmed: frozenset[str]
    ) -> float:
        """How close the affirmed signs come to a pattern, complete or not.

        Two views of the same signs: how much of the pattern's best combination is
        there, and how alike the facts are to the pattern's example. The scale is
        open; a combination that is fully there plus a similar example passes 1.5.
        """
        share = 0.0
        for option in recipe.when:
            whole = sum(map(self.rarity, option))
            there = sum(self.rarity(name) for name in option if name in affirmed)
            share = max(share, there / math.sqrt(whole))
        alike = 0.0
        example = self.examples.get(pattern_id, frozenset())
        if example and affirmed:
            common = sum(self.rarity(name) ** 2 for name in example & affirmed)
            sizes = [
                sum(self.rarity(name) ** 2 for name in signs)
                for signs in (example, affirmed)
            ]
            alike = common / math.sqrt(sizes[0] * sizes[1])
        return share / 3 + 2 * alike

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
        """Every sign of one fact, affirmed, denied or doubted."""
        found: dict[Hit, None] = {}
        for number, clause in enumerate(clauses(text)):
            words = clause.words
            doubtful = bool(set(words) & _DOUBTS)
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
                            frozenset((number, index) for index in used),
                            name not in _OPEN_SIGNS and _denied(clause, used),
                            doubtful,
                            clause.rule,
                            clause.turned,
                        )
                    )
        return tuple(found)


@lru_cache(maxsize=8)
def _lexicon(key: str) -> Lexicon:
    return Lexicon(Symptoms.model_validate_json(key))


_LEXICONS: dict[int, tuple[Symptoms, Lexicon]] = {}


def lexicon(symptoms: Symptoms) -> Lexicon:
    """The compiled lexicon of a catalog, built once per loaded catalog."""
    known = _LEXICONS.get(id(symptoms))
    if known is None or known[0] is not symptoms:
        known = (symptoms, _lexicon(symptoms.model_dump_json()))
        if len(_LEXICONS) > 8:
            _LEXICONS.clear()
        _LEXICONS[id(symptoms)] = known
    return known[1]


# --------------------------------------------------------- signs in the values

_UNITS = frozenset(
    [
        "kg",
        "g",
        "mg",
        "ml",
        "l",
        "cm",
        "mm",
        "m",
        "km",
        "kb",
        "mb",
        "gb",
        "h",
        "hr",
        "min",
        "s",
        "x",
        "am",
        "pm",
        "hours",
        "hour",
        "horas",
        "hora",
        "minutes",
        "minutos",
        "minute",
        "minuto",
        "seconds",
        "segundos",
        "days",
        "day",
        "dias",
        "dia",
        "weeks",
        "semanas",
        "months",
        "meses",
        "mes",
        "years",
        "anos",
        "page",
        "pages",
        "pagina",
        "paginas",
        "per",
        "por",
        "of",
        "de",
        "da",
        "do",
        "to",
        "a",
        "e",
        "and",
        "or",
        "ou",
        "the",
        "in",
        "on",
        "at",
        "em",
        "reais",
        "brl",
        "usd",
        "eur",
        "em",
        "is",
        "was",
    ]
)
_IDENTIFIER = re.compile(r"[a-z0-9][\w@+.\-]*[a-z0-9]", re.IGNORECASE)
_QUOTED = re.compile(r"['\"\u201c\u2018]([^'\"\u201d\u2019\n]{2,60})['\"\u201d\u2019]")
_ADDRESS = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(/\d{1,2})?(?![\d.])")


_MOJIBAKE = re.compile(
    "\ufffd|\u00c3[\u0080-\u00bf\u0192\u201a\u201e\u2020\u2021\u2030]|\u00c2[\u00a0-\u00bf]"
)
_NUMERALS = {
    word: value
    for value, words in enumerate(
        ("um uma one", "dois duas two", "tres three", "quatro four", "cinco five"), 1
    )
    for word in words.split()
}
_ENUMERATION = re.compile(
    r"\b(?:[A-Z\u00c0-\u00dc][\w\u00c0-\u00ff]*(?:,\s+|\s+(?:e|and)\s+)){2,}"
    r"[A-Z\u00c0-\u00dc][\w\u00c0-\u00ff]*"
)
_CHANGE = re.compile(
    r"\b(?:from|de)\s+[^\w\s]{0,2}(?:r\$\s?)?([\w.,]+)['\"]?\s+(?:to|para)\s+"
    r"[^\w\s]{0,2}(?:r\$\s?)?([\w.,]+)"
)


def _primary(text: str) -> tuple[float, int] | None:
    """The usual reading of a written number, and how many digits matter in it."""
    text = text.strip(".,:/")
    if not re.fullmatch(r"\d+(?:[.,]\d+)*", text):
        return None
    whole, mark, part = text.rpartition(
        "," if text.rfind(",") > text.rfind(".") else "."
    )
    if mark and len(part) != 3:
        value = float(re.sub(r"\D", "", whole) + "." + part)
    else:
        value = float(re.sub(r"\D", "", text))
    return value, len(re.sub(r"\D", "", text).strip("0"))


def _counts(folded: str) -> list[int]:
    """How many things each mention counts, in the order told."""
    found: list[int] = []
    for value, label, noun in re.findall(
        r"(?<![\w.,/:\-])(?:(\d{1,3}(?:[.,]\d{3})+|(?!0)\d{1,6}|"
        + "|".join(name for name in _NUMERALS if name not in {"um", "uma", "one"})
        + r")\s+([a-z]{3,})|\w['\"]?\s?\((\d{1,6})\))",
        folded,
    ):
        if noun:
            found.append(int(noun))
        elif label not in _UNITS and value:
            found.append(_NUMERALS.get(value) or int(re.sub(r"\D", "", value)))
    # An emptied selection ("0 selected") is not another way to count the same.
    return [value for value in found if value]


def _decimals(folded: str) -> list[float]:
    """Amounts written with exactly two decimals."""
    return [
        float(re.sub(r"[.,](?=\d{3})", "", whole) + "." + part)
        for whole, part in re.findall(
            r"(?<![\d.,:/])(\d{1,3}(?:[.,]\d{3})*|\d+)[.,](\d{2})(?![\d:/])", folded
        )
    ]


def computed_signs(texts: Sequence[str]) -> frozenset[str]:
    """Signs read from the values of several facts taken together."""
    found: set[str] = set()
    raw = " \n ".join(texts)
    folded = fold(raw)

    twins: dict[str, set[str]] = {}
    for value in [
        *_IDENTIFIER.findall(raw),
        *(m.strip() for m in _QUOTED.findall(raw)),
    ]:
        plain = re.sub(r"[^a-z0-9]", "", reading_terms.fold(value))
        if len(plain) >= 4 and (any(c.isdigit() for c in plain) or "@" in value):
            if re.fullmatch(r"[\d.,/:\-]+", value) and "-" not in value:
                continue
            twins.setdefault(plain, set()).add(value)
    if any(len(values) > 1 for values in twins.values()):
        found.add("value_twin")
    digits = set(re.findall(r"(?<![\d.,/:\-])\d{2,}(?![\d/:\-]|[.,]\d)", raw))
    if any(d.startswith("0") and d.lstrip("0") in digits for d in digits):
        found.add("lost_zeros")

    amounts: list[float] = []
    telling: list[float] = []
    for written in re.findall(_NUMBER, folded):
        reading = _primary(written)
        if reading:
            amounts.append(reading[0])
            if reading[1] > 1:
                telling.append(reading[0])
    # Round values such as 20 and 200 are ten times apart by chance.
    if any(
        a and math.isclose(b / a, factor, rel_tol=1e-6)
        for a in telling
        for b in telling
        for factor in (10, 100, 1000)
    ):
        found.add("magnitude_jump")
    sizes = [value for value in amounts if 0 < value < 1e9]
    for share in sizes:
        for parts in {int(v) for v in sizes if v == int(v) and 2 <= v <= 60}:
            for whole in sizes:
                if whole <= share or whole == parts or share == parts:
                    continue
                gap = abs(share * parts - whole)
                if gap < 1e-9:
                    found.add("even_split")
                elif gap <= 0.011 * parts and share != int(share):
                    found.add("uneven_split")
    if "uneven_split" in found:
        found.discard("even_split")

    if _MOJIBAKE.search(raw):
        found.add("mojibake")

    counts = _counts(folded)
    if re.search(r"\w['\"]?\s?\(\d{1,6}\)", folded):
        found.add("count_label")
    if len(counts) > 1:
        found.add("same_counts" if counts[0] == counts[-1] else "different_counts")

    lists = [
        names
        for match in _ENUMERATION.findall(raw)
        if len(names := tuple(re.split(r",\s*|\s+(?:e|and|y)\s+", match))) >= 3
    ]
    for index, first in enumerate(lists):
        for second in lists[index + 1 :]:
            if set(first) == set(second):
                found.add("same_order" if first == second else "order_changed")

    cents = {round(v, 2) for v in _decimals(folded)}
    if any(round(value + 0.01, 2) in cents for value in cents):
        found.add("off_by_cent")

    change = None
    for match in _CHANGE.finditer(folded):
        change = match
    if change:
        old, new = (value.strip(".,:/") for value in change.groups())
        later = _tokens(folded[change.end() :])
        if new in later:
            found.add("change_kept")
        elif old in later:
            found.add("change_undone")

    networks = []
    for address, prefix in _ADDRESS.findall(raw):
        try:
            networks.append(ipaddress.ip_network(address + prefix, strict=False))
        except ValueError:
            continue
    distinct = list(dict.fromkeys(networks))
    if len(distinct) > 1:
        overlaps = any(
            a.overlaps(b) for i, a in enumerate(distinct) for b in distinct[i + 1 :]
        )
        found.add("networks_overlap" if overlaps else "networks_apart")
    elif len(networks) > 1:
        found.add("networks_overlap")
    return frozenset(found)


# --------------------------------------------------------------- recognition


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
    # The fact whose own values show a computed sign, where one alone does.
    shown_by: dict[str, str] = field(default_factory=dict)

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

    def settles(self, calm: str, surprises: set[str], carriers: Sequence[str]) -> bool:
        """Whether a fact that ends well answers the ones a pattern rests on.

        It does when nothing surprising was told after it, and it speaks of the
        same thing.
        """
        order = [record.id for record in self.records]
        if any(order.index(record) > order.index(calm) for record in surprises):
            return False
        stems = {key: reading_terms.stems(text) for key, text in self.texts.items()}
        return calm in carriers or any(stems[calm] & stems[r] for r in carriers)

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
        shown_by = {
            sign: record.id
            for record in ordered
            for sign in computed_signs([texts[record.id]])
        }
        found.append(
            Facts(
                ordered,
                {record.id: texts[record.id] for record in ordered},
                {record.id: lex.read(texts[record.id]) for record in ordered},
                computed_signs([texts[record.id] for record in ordered]),
                shown_by,
            )
        )
    return found


def _assign(
    signs: Sequence[str], options: dict[str, list[tuple[str, Hit]]]
) -> dict[str, tuple[str, Hit]] | None:
    """One hit per sign so that every sign has a word no other sign uses."""

    def place(
        index: int, chosen: dict[str, tuple[str, Hit]]
    ) -> dict[str, tuple[str, Hit]] | None:
        if index == len(signs):
            return chosen
        name = signs[index]
        for record, hit in options[name]:
            mine = {(record, *word) for word in hit.words}
            clash = False
            for other_record, other in chosen.values():
                theirs = {(other_record, *word) for word in other.words}
                if mine <= theirs or theirs <= mine:
                    clash = True
                    break
            if clash:
                continue
            found = place(index + 1, {**chosen, name: (record, hit)})
            if found:
                return found
        return None

    return place(0, {})


# How much likeness a suggestion needs. A surprise needs the least; facts that only
# describe a screen need more; facts that say "I checked, it is right" need so much
# that only an unanswered combination usually gets there.
ENOUGH_SURPRISE = 1.45
ENOUGH_PLAIN = 1.7
ENOUGH_CHECKED = 2.2
# An affirmed, unanswered combination counts this much on top of the likeness.
COMPLETE = 0.5
# Weaker suggestions beside a clearly better one are noise.
BESIDE_BEST = 0.75
SHOWN = 3


def recognize(lex: Lexicon, facts: Facts) -> list[Recognition]:
    """Patterns these facts make worth a comparison, strongest first."""
    calm = facts.calm(lex)
    affirmed = facts.affirmed(lex)
    options: dict[str, list[tuple[str, Hit]]] = {}
    for record, hits in facts.hits.items():
        for hit in hits:
            if facts.counts(lex, record, hit):
                options.setdefault(hit.sign, []).append((record, hit))
    for listed in options.values():
        listed.sort(key=lambda entry: (entry[1].doubtful, len(entry[1].words)))
    observed = [
        record.id
        for record in facts.records
        if record.observation.provenance == "observed"
    ]
    if not observed:
        return []
    surprise = any(_surprising(lex, name) for name in affirmed)
    enough = ENOUGH_CHECKED if calm else ENOUGH_SURPRISE if surprise else ENOUGH_PLAIN
    found: list[Recognition] = []
    for pattern_id, recipe in lex.symptoms.recipes.items():
        if affirmed & set(recipe.unless):
            continue
        score = lex.likeness(pattern_id, recipe, affirmed)
        if score + COMPLETE < enough:
            continue
        complete = _complete(lex, facts, recipe, affirmed, options, calm)
        if complete:
            score += COMPLETE
        if score < enough:
            continue
        signs = complete or _nearest(lex, pattern_id, recipe, affirmed)
        carried = [options[name][0] for name in signs if name in options]
        carriers = [
            *(facts.shown_by[name] for name in signs if name in facts.shown_by),
            *(record for record, _ in carried),
        ]
        if not carriers:
            continue
        records = tuple(
            sorted(
                dict.fromkeys(carriers),
                key=lambda key: (key not in observed, -carriers.count(key)),
            )
        )
        if records[0] not in observed:
            records = (observed[-1], *records)
        found.append(
            Recognition(
                pattern_id,
                signs,
                records,
                any(hit.doubtful for _, hit in carried),
                any(_surprising(lex, name) for name in signs),
                round(score, 3),
                recipe.compare,
            )
        )
    found.sort(key=lambda item: (-item.score, item.pattern_id))
    return [item for item in found if item.score >= BESIDE_BEST * found[0].score][
        :SHOWN
    ]


def _surprising(lex: Lexicon, name: str) -> bool:
    return name in lex.tension or name in COMPUTED - COMPUTED_PLAIN


def _complete(
    lex: Lexicon,
    facts: Facts,
    recipe: Recipe,
    affirmed: frozenset[str],
    options: dict[str, list[tuple[str, Hit]]],
    calm: frozenset[str],
) -> tuple[str, ...]:
    """The rarest combination that is fully there and that no later fact answers."""
    best: tuple[float, tuple[str, ...]] = (0.0, ())
    for option in recipe.when:
        if not set(option) <= affirmed:
            continue
        placed = _assign([name for name in option if name not in COMPUTED], options)
        if not placed:
            continue
        carriers = [record for record, _ in placed.values()]
        surprises = {
            record
            for name, (record, _) in placed.items()
            if name in lex.tension and name not in _OPEN_SIGNS
        }
        if any(facts.settles(record, surprises, carriers) for record in calm):
            continue
        best = max(best, (sum(map(lex.rarity, option)), tuple(option)))
    return best[1]


def _nearest(
    lex: Lexicon, pattern_id: str, recipe: Recipe, affirmed: frozenset[str]
) -> tuple[str, ...]:
    """The signs that brought a pattern close without completing a combination."""
    partial = max(
        (tuple(name for name in option if name in affirmed) for option in recipe.when),
        key=lambda names: sum(map(lex.rarity, names)),
    )
    shared = sorted(
        lex.examples.get(pattern_id, frozenset()) & affirmed,
        key=lambda name: (-lex.rarity(name), name),
    )
    return tuple(dict.fromkeys((*partial, *shared)))[:3]
