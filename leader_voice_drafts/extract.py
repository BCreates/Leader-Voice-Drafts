"""Pull quotes, facts and topics about one leader out of extracted article text.

Everything returned carries the URL (or ``notes.md``) it came from, so every
later claim can be traced back to a source.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from .fetch import SourceDoc

NOTES_SOURCE = "notes.md"

STOPWORDS = set(
    """
    a about above after again against all also am an and any are as at be because been
    before being below between both but by can could did do does doing down during each
    few for from further had has have having he her here hers herself him himself his how
    i if in into is it its itself just me more most my myself no nor not now of off on
    once only or other our ours ourselves out over own same she should so some such than
    that the their theirs them themselves then there these they this those through to too
    under until up very was we were what when where which while who whom why will with
    would you your yours yourself yourselves said says added told noted according mr ms
    mrs dr one two three also its year years company companies well many much may even
    every across among within like make made new including continue continued become
    since still per around through being able toward towards s t
    """.split()
)

ROLE_WORDS = re.compile(
    r"\b(president|ceo|chief|chairman|chairwoman|chairperson|founder|co-founder|"
    r"director|officer|head|owner|managing|executive|vice[- ]president|coo|cfo)\b",
    re.I,
)
MILESTONE_WORDS = re.compile(
    r"\b(anniversary|founded|joined|launch(?:ed|es)?|appointed|award(?:ed)?|acquired|"
    r"opened|expanded|record|milestone|grew|growth|celebrat\w*|succession|named|"
    r"distributed|exports?|partnership)\b",
    re.I,
)
SPEECH_VERBS = r"(?:said|says|added|adds|told|noted|stressed|explained|recalled|shared|declared|remarked)"
HONORIFIC_NAME = re.compile(r"\b(?:Mr|Ms|Mrs|Dr|Atty|Engr)\.?\s+[A-Z][\w'\-]+")
QUOTE_RE = re.compile(r"[\u201c\"]([^\u201c\u201d\"]{20,}?)[\u201d\"]")
SENT_SPLIT = re.compile(r"(?<=[.!?])[\"\u201d']?\s+(?=[\u201c\"A-Z0-9])")


@dataclass
class Leader:
    name: str
    aliases: list[str] = field(default_factory=list)
    companies: list[str] = field(default_factory=list)
    role: str = ""
    # Other people whose names overlap the leader's (a parent, a namesake).
    exclude: list[str] = field(default_factory=list)

    def name_patterns(self) -> list[str]:
        names = [self.name] + [a for a in self.aliases if a]
        return sorted({n.strip() for n in names if n.strip()}, key=len, reverse=True)

    def name_regex(self) -> re.Pattern:
        alts = "|".join(re.escape(n) for n in self.name_patterns())
        return re.compile(rf"\b(?:{alts})\b")

    def exclude_regex(self) -> Optional[re.Pattern]:
        names = [e.strip() for e in self.exclude if e.strip()]
        if not names:
            return None
        alts = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        return re.compile(rf"\b(?:{alts})\b")

    def leader_mentions(self, text: str) -> list[re.Match]:
        """Matches of the leader's names that are not part of an excluded name."""
        ex = self.exclude_regex()
        spans = [m.span() for m in ex.finditer(text)] if ex else []
        return [
            m for m in self.name_regex().finditer(text)
            if not any(a <= m.start() < b or a < m.end() <= b for a, b in spans)
        ]

    def company_regex(self) -> Optional[re.Pattern]:
        if not self.companies:
            return None
        alts = "|".join(re.escape(c) for c in sorted(self.companies, key=len, reverse=True))
        return re.compile(rf"\b(?:{alts})\b|\bthe (?:company|firm|group)\b", re.I)


@dataclass
class Quote:
    id: str
    text: str
    source: str


@dataclass
class Fact:
    id: str
    text: str
    kind: str
    source: str


@dataclass
class Evidence:
    leader: Leader
    quotes: list[Quote]
    facts: list[Fact]
    topics: list[str]
    failures: list[tuple[str, str]] = field(default_factory=list)

    def by_id(self) -> dict[str, object]:
        out: dict[str, object] = {q.id: q for q in self.quotes}
        out.update({f.id: f for f in self.facts})
        return out

    def corpus(self) -> str:
        return "\n".join([q.text for q in self.quotes] + [f.text for f in self.facts])

    def to_dict(self) -> dict:
        return {
            "leader": asdict(self.leader),
            "quotes": [asdict(q) for q in self.quotes],
            "facts": [asdict(f) for f in self.facts],
            "topics": self.topics,
            "failures": [{"url": u, "reason": r} for u, r in self.failures],
        }


# ---------------------------------------------------------------- notes.md

def parse_notes(text: str, slug: str = "") -> tuple[Leader, list[str]]:
    """Read ``Name:``, ``Aliases:``, ``Company:``, ``Role:`` fields and
    ``- bullet`` facts from notes.md."""
    fields: dict[str, str] = {}
    bullets: list[str] = []
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)  # comments are for humans only
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("<!--"):
            continue
        m = re.match(r"^(name|aliases|company|companies|role|exclude)\s*:\s*(.*)$", line, re.I)
        if m:
            fields[m.group(1).lower()] = m.group(2).strip()
            continue
        if line.startswith(("- ", "* ")):
            item = line[2:].strip()
            if item:
                bullets.append(item)
    name = fields.get("name") or slug.replace("-", " ").replace("_", " ").title()
    split = lambda s: [p.strip() for p in re.split(r";", s or "") if p.strip()]
    leader = Leader(
        name=name,
        aliases=split(fields.get("aliases", "")),
        companies=split(fields.get("company", "") or fields.get("companies", "")),
        role=fields.get("role", ""),
        exclude=split(fields.get("exclude", "")),
    )
    return leader, bullets


def load_leader(folder: Path) -> tuple[Leader, list[str]]:
    notes = folder / "notes.md"
    text = notes.read_text(encoding="utf-8") if notes.exists() else ""
    return parse_notes(text, folder.name)


# ---------------------------------------------------------------- text utils

def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]


ABBREV_END = re.compile(r"(?:\b[A-Z]|\b(?:Mr|Ms|Mrs|Dr|Jr|Sr|Inc|Corp|Co|Ltd|St|No|Atty|Engr|Gov|Sen|Rep))\.$")


def sentences(text: str) -> list[str]:
    out = []
    for para in paragraphs(text):
        for piece in (s.strip() for s in SENT_SPLIT.split(para) if s.strip()):
            if out and out[-1][1] is para and ABBREV_END.search(out[-1][0]):
                out[-1] = (out[-1][0] + " " + piece, para)  # "Jose B. Soberano", "Corp. has"
            else:
                out.append((piece, para))
    return [s for s, _ in out]


def _strip_quotes(text: str) -> str:
    return QUOTE_RE.sub(" ", text)


def _segment_after(para: str, end: int) -> str:
    rest = para[end:]
    m = re.search(r"[.!?](?:\s|$)|[\u201c\"]", rest)
    return rest[: m.start() + 1] if m else rest


def _segment_before(para: str, start: int) -> str:
    head = para[:start]
    cut = max(head.rfind(". "), head.rfind("\u201d"), head.rfind('"'), head.rfind("? "), head.rfind("! "))
    return head[cut + 1 :] if cut >= 0 else head


def _last_speaker_before(text_before: str, leader: Leader) -> Optional[str]:
    """Who was named last in the non-quoted text before a quote: 'leader',
    'other', or None."""
    plain = _strip_quotes(text_before)
    last_leader = max((m.end() for m in leader.leader_mentions(plain)), default=-1)
    ex = leader.exclude_regex()
    others = [m.end() for m in ex.finditer(plain)] if ex else []
    others += [m.end() for m in HONORIFIC_NAME.finditer(plain) if not leader.leader_mentions(m.group(0))]
    others += [
        m.end()
        for m in re.finditer(rf"\b([A-Z][\w'\-]+(?:\s[A-Z][\w'\-]+)+)\s+{SPEECH_VERBS}\b", plain)
        if not leader.leader_mentions(m.group(1))
    ]
    last_other = max(others, default=-1)
    if last_leader < 0 and last_other < 0:
        return None
    return "leader" if last_leader > last_other else "other"


def attribute(segment: str, leader: Leader, text_before: str) -> Optional[str]:
    """Decide who an attribution segment points at."""
    if leader.leader_mentions(segment):
        return "leader"
    ex = leader.exclude_regex()
    if ex and ex.search(segment):
        return "other"
    if not re.search(rf"\b{SPEECH_VERBS}\b", segment, re.I):
        return None
    if re.search(rf"\b(?:he|she|they)\s+{SPEECH_VERBS}\b|\b{SPEECH_VERBS}\s+(?:he|she)\b", segment, re.I):
        return _last_speaker_before(text_before, leader)
    return "other"


def find_leader_quotes(doc: SourceDoc, leader: Leader) -> list[str]:
    found: list[str] = []
    paras = paragraphs(doc.text)
    for i, para in enumerate(paras):
        before_paras = "\n".join(paras[:i])
        prev_speaker: Optional[str] = None
        for m in QUOTE_RE.finditer(para):
            quote = " ".join(m.group(1).split()).rstrip(",")
            seg = _segment_before(para, m.start()) + " " + _segment_after(para, m.end())
            who = attribute(seg, leader, before_paras + "\n" + para[: m.start()])
            if who is None:
                who = prev_speaker
            prev_speaker = who
            if who == "leader" and len(quote.split()) >= 4:
                found.append(quote)
    return found


def fact_kind(sentence: str) -> Optional[str]:
    if ROLE_WORDS.search(sentence):
        return "role"
    if MILESTONE_WORDS.search(sentence):
        return "milestone"
    if re.search(r"\d", sentence):
        return "number"
    return None


def find_facts(doc: SourceDoc, leader: Leader) -> list[tuple[str, str]]:
    comp_re = leader.company_regex()
    named_company = [c for c in leader.companies if re.search(rf"\b{re.escape(c)}\b", doc.text)]
    if not (leader.leader_mentions(doc.text) or named_company):
        return []  # "the company" alone does not tie an article to this leader
    out = []
    for sent in sentences(doc.text):
        if len(sent) > 450 or len(sent.split()) < 6:
            continue
        if re.search(r'[\u201c\u201d"]', sent):
            continue  # quoted speech is handled as a quote, not a fact
        about = leader.leader_mentions(sent) or (comp_re is not None and comp_re.search(sent))
        if not about:
            continue
        kind = fact_kind(sent)
        if kind:
            out.append((" ".join(sent.split()), kind))
    return out


def find_topics(texts: Iterable[str], leader: Leader, top: int = 8) -> list[str]:
    exclude = {w.lower() for n in leader.name_patterns() + leader.companies for w in n.split()}
    counts: Counter = Counter()
    for t in texts:
        for w in re.findall(r"[A-Za-z][A-Za-z'\-]{3,}", t):
            lw = w.lower().strip("'-")
            if lw in STOPWORDS or lw in exclude or lw.endswith("'s"):
                continue
            counts[lw] += 1
    return [w for w, c in counts.most_common(top * 3) if c >= 1][:top]


def build_evidence(
    docs: list[SourceDoc], leader: Leader, note_bullets: list[str],
    failures: Optional[list[tuple[str, str]]] = None,
) -> Evidence:
    quotes: list[Quote] = []
    facts: list[Fact] = []
    seen_q: set[str] = set()
    seen_f: set[str] = set()
    for doc in docs:
        for q in find_leader_quotes(doc, leader):
            key = q.lower()
            if key not in seen_q:
                seen_q.add(key)
                quotes.append(Quote(id=f"Q{len(quotes) + 1}", text=q, source=doc.url))
        for text, kind in find_facts(doc, leader):
            key = text.lower()
            if key not in seen_f:
                seen_f.add(key)
                facts.append(Fact(id=f"F{len(facts) + 1}", text=text, kind=kind, source=doc.url))
    n = 0
    if leader.role:
        n += 1
        facts.append(Fact(id=f"N{n}", text=f"{leader.name}: {leader.role}", kind="role", source=NOTES_SOURCE))
    for b in note_bullets:
        n += 1
        facts.append(Fact(id=f"N{n}", text=b, kind=fact_kind(b) or "note", source=NOTES_SOURCE))
    topics = find_topics([q.text for q in quotes] + [f.text for f in facts], leader)
    return Evidence(leader=leader, quotes=quotes, facts=facts, topics=topics, failures=list(failures or []))
