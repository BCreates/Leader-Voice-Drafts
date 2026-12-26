"""Draft generation through the OpenAI API, with the post-check and one retry."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Callable, Optional

from .extract import Evidence, NOTES_SOURCE
from .rules import MAX_HASHTAGS, MAX_WORDS, MIN_WORDS, Claim, check_draft

log = logging.getLogger("leader_voice_drafts")

DEFAULT_MODEL = "gpt-4o-mini"

ANGLES = [
    ("milestone", "Milestone story: tell the story of one specific milestone from the facts."),
    ("lesson", "Lesson learned: one lesson the leader takes from their journey, grounded in the facts."),
    ("thanks", "Thank you: thank the team, partners or city/community, grounded in the facts."),
]

# A completion function takes (system, user) prompts and returns the raw reply.
Completer = Callable[[str, str], str]


@dataclass
class Draft:
    angle: str
    text: str
    claims: list[Claim] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    attempts: int = 0

    @property
    def flagged(self) -> bool:
        return bool(self.problems)


def openai_completer(model: Optional[str] = None) -> Completer:
    """Build a completer backed by the OpenAI API. The key is read from the
    OPENAI_API_KEY environment variable only."""
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set. Put it in your environment or .env file.")
    from openai import OpenAI

    client = OpenAI()  # reads OPENAI_API_KEY from the environment
    use_model = model or os.environ.get("LVD_MODEL") or DEFAULT_MODEL

    def complete(system: str, user: str) -> str:
        resp = client.chat.completions.create(
            model=use_model,
            temperature=0.6,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""

    return complete


SYSTEM_PROMPT = f"""You ghostwrite LinkedIn posts for a family business leader, in their own voice,
first person. A human editor reviews every draft; nothing is posted automatically.

Hard rules:
1. Use ONLY facts and quotes from the EVIDENCE list. Invent nothing: no new numbers, names, dates, places or events.
2. {MIN_WORDS} to {MAX_WORDS} words.
3. No dashes of any kind (no hyphen used as a dash, no en dash, no em dash, no number ranges). Use commas or full stops. Hyphenated compound words are fine.
4. Write every number in digits (40, not forty).
5. No emoji. At most {MAX_HASHTAGS} hashtags, on the last line.
6. Never use "game changer" or "let's dive in".
7. The first sentence opens with a specific moment or number from the evidence.
8. The post ends with a question to readers (before any hashtags).

Reply as JSON: {{"text": "<post>", "claims": [{{"claim": "<a factual claim in the post>", "sources": ["<evidence id>", ...]}}]}}
List every factual claim in the post and the evidence ids (Q#, F#, N#) that support it."""


def build_user_prompt(ev: Evidence, voice: dict, angle_desc: str, feedback: Optional[list[str]] = None) -> str:
    lines = [
        f"LEADER: {ev.leader.name}" + (f", {ev.leader.role}" if ev.leader.role else ""),
        f"COMPANY: {', '.join(ev.leader.companies) or 'see evidence'}",
        f"ANGLE: {angle_desc}",
        "",
        "VOICE:",
        f"- tone: {'; '.join(voice['tone'])}",
        f"- sentence length: {voice['sentence_length']}",
        f"- words they repeat: {', '.join(voice['repeated_words'])}",
        f"- topics: {', '.join(voice['topics'])}",
        "",
        "EVIDENCE (the only facts you may use):",
    ]
    for q in ev.quotes:
        lines.append(f"[{q.id}] QUOTE by the leader: \"{q.text}\"")
    for f in ev.facts:
        src = "editor notes" if f.source == NOTES_SOURCE else "article"
        lines.append(f"[{f.id}] FACT ({f.kind}, {src}): {f.text}")
    if feedback:
        lines += ["", "Your previous draft broke these rules. Fix all of them:", *[f"- {p}" for p in feedback]]
    return "\n".join(lines)


def parse_reply(raw: str) -> tuple[str, list[Claim]]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        data = json.loads(raw[start : end + 1]) if start >= 0 and end > start else {"text": raw}
    claims = [
        Claim(claim=str(c.get("claim", "")).strip(), sources=[str(s).strip() for s in c.get("sources", [])])
        for c in data.get("claims", []) or []
        if isinstance(c, dict)
    ]
    return str(data.get("text", "")).strip(), claims


def generate_draft(ev: Evidence, voice: dict, angle: str, angle_desc: str, complete: Completer) -> Draft:
    """Generate one draft; on rule failure retry once with feedback, then flag."""
    valid = list(ev.by_id().keys())
    corpus = ev.corpus()
    feedback: Optional[list[str]] = None
    draft = Draft(angle=angle, text="")
    for attempt in (1, 2):
        try:
            raw = complete(SYSTEM_PROMPT, build_user_prompt(ev, voice, angle_desc, feedback))
            text, claims = parse_reply(raw)
        except Exception as exc:
            log.warning("generation failed for %s (attempt %d): %s", angle, attempt, exc)
            text, claims = "", []
        problems = check_draft(text, corpus=corpus, claims=claims, valid_ids=valid) if text else ["empty draft"]
        draft = Draft(angle=angle, text=text, claims=claims, problems=problems, attempts=attempt)
        if not problems:
            break
        log.info("draft %s attempt %d failed: %s", angle, attempt, "; ".join(problems))
        feedback = problems
    return draft


def generate_all(ev: Evidence, voice: dict, complete: Completer) -> list[Draft]:
    return [generate_draft(ev, voice, a, d, complete) for a, d in ANGLES]
