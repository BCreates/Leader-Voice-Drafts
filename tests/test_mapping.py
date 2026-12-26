from leader_voice_drafts.extract import build_evidence, parse_notes
from leader_voice_drafts.fetch import SourceDoc, extract_text
from leader_voice_drafts.generate import parse_reply
from leader_voice_drafts.report import map_claims
from leader_voice_drafts.rules import Claim
from tests.conftest import LEADER_NOTES

URL = "https://news.example.test/dizon-ceo"


def make_evidence(article_html):
    leader, bullets = parse_notes(LEADER_NOTES)
    return build_evidence([SourceDoc(URL, "", extract_text(article_html, URL))], leader, bullets)


def test_claims_map_to_quotes_facts_and_notes(article_html):
    ev = make_evidence(article_html)
    q1 = ev.quotes[0]
    fact = next(f for f in ev.facts if "2009" in f.text)
    note = next(f for f in ev.facts if f.source == "notes.md" and "35" in f.text)
    mapped = map_claims(
        [Claim("ovens at 4 a.m.", [q1.id]), Claim("joined in 2009", [fact.id, note.id]), Claim("made up", ["F404"])],
        ev,
    )
    assert mapped[0].ok and mapped[0].evidence[0].source == URL and mapped[0].evidence[0].text == q1.text
    assert mapped[1].ok and [e.source for e in mapped[1].evidence] == [URL, "notes.md"]
    assert not mapped[2].ok and mapped[2].unknown_ids == ["F404"]


def test_parse_reply_reads_json_and_tolerates_wrapping():
    raw = 'Here you go:\n{"text": "Hello?", "claims": [{"claim": "c", "sources": ["Q1"]}]}\n'
    text, claims = parse_reply(raw)
    assert text == "Hello?"
    assert claims == [Claim("c", ["Q1"])]
