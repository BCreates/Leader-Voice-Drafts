"""Claim-to-source mapping and drafts.md rendering."""

from __future__ import annotations

from dataclasses import dataclass, field

from .extract import Evidence, Fact, Quote
from .generate import Draft
from .rules import Claim

ANGLE_TITLES = {"milestone": "Milestone story", "lesson": "Lesson learned", "thanks": "Thank you"}


@dataclass
class MappedClaim:
    claim: str
    evidence: list[object] = field(default_factory=list)  # Quote | Fact
    unknown_ids: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.evidence) and not self.unknown_ids


def map_claims(claims: list[Claim], ev: Evidence) -> list[MappedClaim]:
    """Resolve each claim's source ids to the quote or fact (and its URL)."""
    index = ev.by_id()
    out = []
    for c in claims:
        found = [index[s] for s in c.sources if s in index]
        unknown = [s for s in c.sources if s not in index]
        out.append(MappedClaim(claim=c.claim, evidence=found, unknown_ids=unknown))
    return out


def _describe(e: object) -> str:
    if isinstance(e, Quote):
        return f"[{e.id}] quote: \"{e.text}\" ({e.source})"
    if isinstance(e, Fact):
        return f"[{e.id}] fact: {e.text} ({e.source})"
    return str(e)


def render_drafts_md(drafts: list[Draft], ev: Evidence, model: str) -> str:
    out = [
        f"# LinkedIn drafts: {ev.leader.name}",
        "",
        "**FOR EDITOR REVIEW. Nothing here has been posted.** An editor must check every claim "
        "against its source, edit, and approve before anything is published.",
        "",
        f"Model: {model}. Quotes: {len(ev.quotes)}. Facts: {len(ev.facts)}.",
        "",
    ]
    for i, d in enumerate(drafts, 1):
        title = ANGLE_TITLES.get(d.angle, d.angle)
        status = "FLAGGED: failed the rule check after retry" if d.flagged else "Passed rule check"
        out += [f"## Draft {i}: {title}", "", f"Status: **{status}** (attempts: {d.attempts})"]
        if d.flagged:
            out += ["", "Problems:", *[f"- {p}" for p in d.problems]]
        out += ["", d.text or "_(no text generated)_", "", "### Sources"]
        mapped = map_claims(d.claims, ev)
        if not mapped:
            out.append("- No claims were mapped to sources. Treat every statement as unverified.")
        for m in mapped:
            out.append(f"- Claim: {m.claim}")
            for e in m.evidence:
                out.append(f"  - {_describe(e)}")
            for u in m.unknown_ids:
                out.append(f"  - UNKNOWN source id {u}: not in the evidence, verify or remove")
            if not m.evidence and not m.unknown_ids:
                out.append("  - NO SOURCE: verify or remove")
        out.append("")
    return "\n".join(out)
