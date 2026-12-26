"""Post-check rules every draft must pass before it reaches the editor.

``check_draft`` returns a list of human readable violations; an empty list
means the draft passed. The checks are deliberately strict and mechanical: they
catch rule breaks, they do not replace the editor's judgement.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

MIN_WORDS = 120
MAX_WORDS = 200
MAX_HASHTAGS = 2

BANNED_PHRASES = {
    "game changer": re.compile(r"\bgame[\s\-\u2010\u2011]?changer", re.I),
    "let's dive in": re.compile(r"\blet[\u2019']?s\s+dive\s+in\b", re.I),
}

# Dash characters that are always dashes (figure, en, em, horizontal bar,
# minus sign, small/fullwidth hyphen-minus used as dash).
DASH_CHARS = re.compile(r"[\u2012\u2013\u2014\u2015\u2212\uFE58\uFE63\uFF0D]")
# Hyphen characters (hyphen-minus, Unicode hyphen, non-breaking hyphen) used AS
# a dash: spaced, doubled, a numeric range, a bullet, or dangling at a word edge.
HYPHEN_AS_DASH = re.compile(
    r"(?:^|\s)[\-\u2010\u2011]+(?:\s|$)"   # spaced: "word - word", "word -", line bullet
    r"|[\-\u2010\u2011]{2,}"               # doubled: "word--word"
    r"|\d[\-\u2010\u2011]\d"               # range: "2010-2026"
    r"|\w[\-\u2010\u2011](?=\s)"           # dangling: "growth- and"
    r"|(?<=\s)[\-\u2010\u2011]\w",         # leading: "growth -and"
    re.M,
)

EMOJI = re.compile(
    "["
    "\U0001F000-\U0001FAFF"  # pictographs, emoticons, transport, symbols, flags
    "\u2600-\u27BF"          # misc symbols and dingbats
    "\u2B00-\u2BFF"          # stars, arrows used as emoji
    "\u231A\u231B\u23E9-\u23FA"
    "\uFE0F\u200D\u20E3"     # variation selector, ZWJ, keycap
    "]"
)

# "one" is excluded on purpose: it is mostly a pronoun ("no one", "one of").
NUMBER_WORDS = (
    "two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty "
    "seventy eighty ninety hundred thousand million billion trillion"
).split()
NUMBER_WORD_RE = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", re.I)

MONTHS = (
    "january february march april may june july august september october november december "
    "jan feb mar apr jun jul aug sep sept oct nov dec"
).split()
WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
MOMENT_PHRASES = re.compile(
    r"\b(yesterday|today|tonight|this morning|this afternoon|this evening|last night|"
    r"last week|last month|last year|that day|that morning|that night|the day|"
    r"the morning|the night|the moment|years ago|months ago|weeks ago|days ago|"
    r"when i|when we|i remember|i still remember)\b",
    re.I,
)

HASHTAG_RE = re.compile(r"(?<![\w&])#\w+")

WORDS_TO_DIGITS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
}


def body_without_hashtags(text: str) -> str:
    return HASHTAG_RE.sub(" ", text)


def word_count(text: str) -> int:
    return len(re.findall(r"[^\s]+", body_without_hashtags(text).replace("#", " ")))


def first_sentence(text: str) -> str:
    body = text.strip()
    m = re.search(r"[.!?](?:\s|$)", body)
    return body[: m.end()].strip() if m else body


def closing_text(text: str) -> str:
    """The last non-empty line with any trailing hashtags removed."""
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    while lines and not body_without_hashtags(lines[-1]).strip():
        lines.pop()
    if not lines:
        return ""
    return re.sub(r"(\s*#\w+)+\s*$", "", lines[-1]).strip()


def numbers_in(text: str) -> list[str]:
    return [n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def evidence_numbers(corpus: str) -> set[str]:
    nums = set(numbers_in(corpus))
    for w in re.findall(r"[A-Za-z]+", corpus):
        v = WORDS_TO_DIGITS.get(w.lower())
        if v is not None:
            nums.add(str(v))
    # "40th" -> "40", "45%" -> "45" already handled by the digit regex.
    return nums


@dataclass
class Claim:
    claim: str
    sources: list[str] = field(default_factory=list)


def check_draft(
    text: str,
    corpus: Optional[str] = None,
    claims: Optional[Iterable[Claim]] = None,
    valid_ids: Optional[Iterable[str]] = None,
) -> list[str]:
    """Return every rule the draft breaks. ``corpus`` (all quote and fact text)
    and ``claims``/``valid_ids`` enable the sources-only checks."""
    problems: list[str] = []
    body = body_without_hashtags(text)

    n = word_count(text)
    if not (MIN_WORDS <= n <= MAX_WORDS):
        problems.append(f"length: {n} words (needs {MIN_WORDS} to {MAX_WORDS})")

    if DASH_CHARS.search(text):
        problems.append("dash: contains an en dash, em dash or other dash character")
    m = HYPHEN_AS_DASH.search(body)
    if m:
        problems.append(f"dash: hyphen used as a dash near {m.group(0).strip()!r}")

    if EMOJI.search(text):
        problems.append("emoji: contains an emoji or pictograph")

    tags = HASHTAG_RE.findall(text)
    if len(tags) > MAX_HASHTAGS:
        problems.append(f"hashtags: {len(tags)} used (max {MAX_HASHTAGS})")

    for label, rx in BANNED_PHRASES.items():
        if rx.search(text):
            problems.append(f"banned phrase: {label!r}")

    words = sorted({w.lower() for w in NUMBER_WORD_RE.findall(body)})
    if words:
        problems.append("numbers: write numbers as digits, found " + ", ".join(words))

    opener = first_sentence(body)
    low = opener.lower()
    has_moment = (
        bool(re.search(r"\d", opener))
        or any(re.search(rf"\b{m}\b", low) for m in MONTHS + WEEKDAYS)
        or bool(MOMENT_PHRASES.search(opener))
    )
    if not has_moment:
        problems.append("opening: first sentence needs a specific moment or number")

    if not closing_text(text).endswith("?"):
        problems.append("ending: must end with a question")

    if corpus is not None:
        allowed = evidence_numbers(corpus)
        unknown = sorted({x for x in numbers_in(body) if x not in allowed})
        if unknown:
            problems.append("facts: numbers not found in sources or notes: " + ", ".join(unknown))

    if claims is not None:
        claims = list(claims)
        valid = set(valid_ids or [])
        if not claims:
            problems.append("facts: no claims mapped to sources")
        for c in claims:
            if not c.sources:
                problems.append(f"facts: claim has no source: {c.claim!r}")
            bad = [s for s in c.sources if s not in valid]
            if bad:
                problems.append(f"facts: unknown source id(s) {', '.join(bad)} for claim {c.claim!r}")

    return problems
