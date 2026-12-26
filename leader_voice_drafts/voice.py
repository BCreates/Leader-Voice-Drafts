"""Build a voice profile (voice.md) from the leader's own quotes."""

from __future__ import annotations

import re
from collections import Counter

from .extract import STOPWORDS, Evidence

WARM = {"grateful", "thank", "thanks", "humbly", "humble", "blessed", "honored", "proud", "gratitude", "trust"}
FORWARD = {"future", "growth", "grow", "next", "vision", "build", "expand", "generations", "momentum"}
FORMAL = {"respect", "responsibility", "commitment", "governance", "deliberate", "legacy"}


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def voice_profile(ev: Evidence) -> dict:
    quotes = [q.text for q in ev.quotes]
    words = [w.lower() for q in quotes for w in re.findall(r"[A-Za-z']+", q)]
    sents = [s for q in quotes for s in _sentences(q)]
    avg = round(sum(len(s.split()) for s in sents) / len(sents), 1) if sents else 0.0
    i_count = sum(1 for w in words if w in {"i", "my", "me"})
    we_count = sum(1 for w in words if w in {"we", "our", "us"})
    tone = []
    if WARM & set(words):
        tone.append("warm and grateful")
    if FORWARD & set(words):
        tone.append("forward looking")
    if FORMAL & set(words):
        tone.append("formal and respectful")
    if we_count > i_count:
        tone.append("speaks as 'we' (team first)")
    elif i_count > we_count:
        tone.append("speaks as 'I' (personal)")
    if not tone:
        tone.append("not enough quotes to judge; editor to describe")
    if avg >= 25:
        length = f"long, layered sentences (about {avg} words each)"
    elif avg >= 14:
        length = f"medium sentences (about {avg} words each)"
    elif avg > 0:
        length = f"short, direct sentences (about {avg} words each)"
    else:
        length = "unknown (no quotes found)"
    counts = Counter(w for w in words if w not in STOPWORDS and len(w) > 3)
    repeated = [w for w, c in counts.most_common(12) if c >= 2] or [w for w, _ in counts.most_common(6)]
    return {
        "tone": tone,
        "sentence_length": length,
        "avg_sentence_words": avg,
        "repeated_words": repeated,
        "topics": ev.topics,
        "samples": ev.quotes[:5],
    }


def render_voice_md(ev: Evidence, profile: dict) -> str:
    L = ev.leader
    out = [
        f"# Voice profile: {L.name}",
        "",
        "Built only from public sources and editor notes. For editor review.",
        "",
        f"- Company: {', '.join(L.companies) or 'not set in notes.md'}",
        f"- Role: {L.role or 'see facts'}",
        f"- Quotes found: {len(ev.quotes)}; facts found: {len(ev.facts)}",
        "",
        "## Tone",
        *[f"- {t}" for t in profile["tone"]],
        "",
        "## Sentence length",
        f"- {profile['sentence_length']}",
        "",
        "## Repeated words",
        f"- {', '.join(profile['repeated_words']) or 'none found'}",
        "",
        "## Topics",
        f"- {', '.join(profile['topics']) or 'none found'}",
        "",
        "## Sample quotes",
    ]
    if profile["samples"]:
        for q in profile["samples"]:
            out.append(f"- [{q.id}] \"{q.text}\"  \n  Source: {q.source}")
    else:
        out.append("- No direct quotes by this leader were found. Add sources with quotes.")
    if len(profile["samples"]) < 5:
        out.append("")
        out.append(f"Note: only {len(profile['samples'])} of 5 sample quotes found in the sources.")
    out += ["", "## Facts", *[f"- [{f.id}] ({f.kind}) {f.text}  \n  Source: {f.source}" for f in ev.facts]]
    if ev.failures:
        out += ["", "## Skipped sources", *[f"- {u}: {r}" for u, r in ev.failures]]
    return "\n".join(out) + "\n"
