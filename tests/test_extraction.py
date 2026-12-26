from leader_voice_drafts.extract import build_evidence, parse_notes
from leader_voice_drafts.fetch import SourceDoc, extract_text, load_sources
from tests.conftest import LEADER_NOTES

URL = "https://news.example.test/dizon-ceo"


def evidence(article_html):
    text = extract_text(article_html, URL)
    leader, bullets = parse_notes(LEADER_NOTES)
    return build_evidence([SourceDoc(URL, "", text)], leader, bullets)


def test_extract_text_drops_boilerplate(article_html):
    text = extract_text(article_html, URL)
    assert "appointed chief operating officer Lucia Dizon" in text
    assert "Buy one get one free" not in text
    assert "All rights reserved" not in text


def test_parse_notes_fields():
    leader, bullets = parse_notes(LEADER_NOTES)
    assert leader.name == "Lucia Dizon"
    assert "Dizon" in leader.aliases
    assert leader.companies == ["Dizon Bakeshop Corp.", "Dizon Bakeshop"]
    assert leader.exclude == ["Ramon Dizon", "Mr. Dizon"]
    assert bullets == ["Dizon Bakeshop turned 35 in 2026"]


def test_parse_notes_defaults_name_from_slug():
    leader, _ = parse_notes("", "jose-franco-soberano")
    assert leader.name == "Jose Franco Soberano"


def test_quotes_attributed_to_leader_only(article_html):
    ev = evidence(article_html)
    texts = [q.text for q in ev.quotes]
    # "she said" resolves to the last named person (the leader)
    assert any(t.startswith("Every morning at 4 a.m.") for t in texts)
    # "Dizon said" and "Dizon added", plus the continuation quote
    assert any(t.startswith("I am grateful to our bakers") for t in texts)
    assert any(t.startswith("Our family learned") for t in texts)
    assert any(t.startswith("That lesson came from my father") for t in texts)
    # the father's quotes (both, including the unattributed follow-up) are excluded
    assert not any("ready to lead" in t for t in texts)
    assert not any(t.startswith("I trust her") for t in texts)
    # another person's quote is excluded
    assert not any("delivery fleet" in t for t in texts)
    assert all(q.source == URL for q in ev.quotes)


def test_facts_have_sources_and_kinds(article_html):
    ev = evidence(article_html)
    by_text = {f.text: f for f in ev.facts}
    joined = next(t for t in by_text if t.startswith("Lucia Dizon joined the company in 2009"))
    assert by_text[joined].source == URL
    assert any("1,200 people" in t for t in by_text)
    assert any("P2.4 billion" in t for t in by_text)
    # quoted speech never becomes a fact; unrelated person sentences are skipped
    assert not any("\u201d" in t or '"' in t for t in by_text)
    assert not any("Paolo Reyes" in t for t in by_text)
    notes = [f for f in ev.facts if f.source == "notes.md"]
    assert [f.id for f in notes] == ["N1", "N2"]
    assert ev.topics


def test_load_sources_skips_failures(tmp_path, article_html):
    def fetch(url):
        if url.endswith("ok"):
            return article_html
        if url.endswith("empty"):
            return "<html><body></body></html>"
        raise IOError("boom")

    docs, failures = load_sources(
        ["https://a.test/ok", "https://a.test/bad", "https://a.test/empty"], tmp_path / "cache", fetch
    )
    assert [d.url for d in docs] == ["https://a.test/ok"]
    assert [u for u, _ in failures] == ["https://a.test/bad", "https://a.test/empty"]
    # second load is served from the cache without calling the fetcher
    docs2, _ = load_sources(["https://a.test/ok"], tmp_path / "cache", lambda u: (_ for _ in ()).throw(AssertionError))
    assert docs2[0].text == docs[0].text


def test_parse_notes_ignores_html_comments():
    leader, bullets = parse_notes("Name: Real Name\n<!--\nName: Other Person\n- not a fact\n-->\n- real fact\n")
    assert leader.name == "Real Name"
    assert bullets == ["real fact"]


def test_example_folder_notes_parse():
    from pathlib import Path

    from leader_voice_drafts.extract import load_leader
    from leader_voice_drafts.fetch import read_sources_file

    folder = Path(__file__).resolve().parent.parent / "leaders" / "example"
    leader, _ = load_leader(folder)
    assert leader.name == "Jose Franco Soberano"
    assert len(read_sources_file(folder / "sources.txt")) == 2


def test_sentence_split_keeps_initials_and_abbreviations():
    from leader_voice_drafts.extract import sentences

    got = sentences("Acme Corp. named Jose B. Soberano as CEO. He joined in 2010.")
    assert got == ["Acme Corp. named Jose B. Soberano as CEO.", "He joined in 2010."]


def test_unrelated_article_gives_no_facts():
    leader, _ = parse_notes(LEADER_NOTES)
    other = SourceDoc("https://x.test", "", "The company marked its 40th anniversary in 2026 with a party for staff.")
    ev = build_evidence([other], leader, [])
    assert [f for f in ev.facts if f.source != "notes.md"] == [] and ev.quotes == []
