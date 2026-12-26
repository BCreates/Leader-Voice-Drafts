import json

import pytest

from leader_voice_drafts.cli import main
from leader_voice_drafts.fetch import cache_path
from leader_voice_drafts.pipeline import run
from tests.sample_drafts import GOOD, GOOD_CLAIMS


def test_dry_run_end_to_end_no_network(leader_folder):
    folder, fake_fetch = leader_folder
    res = run(folder, dry_run=True, fetcher=fake_fetch)
    voice = (folder / "output" / "voice.md").read_text(encoding="utf-8")
    assert res.drafts_path is None and not (folder / "output" / "drafts.md").exists()
    assert "# Voice profile: Lucia Dizon" in voice
    for section in ("## Tone", "## Sentence length", "## Repeated words", "## Topics", "## Sample quotes"):
        assert section in voice
    assert "Source: https://news.example.test/dizon-ceo" in voice
    assert "broken.example.test/404" in voice  # skipped source is reported
    log = (folder / "output" / "run.log").read_text(encoding="utf-8")
    assert "SKIP fetch failed: https://broken.example.test/404" in log
    data = json.loads((folder / "output" / "evidence.json").read_text(encoding="utf-8"))
    assert data["quotes"] and all(q["source"] for q in data["quotes"])


def test_cli_dry_run_uses_cache_offline(leader_folder, article_html, capsys):
    folder, _ = leader_folder
    url = "https://news.example.test/dizon-ceo"
    (folder / "sources.txt").write_text(url + "\n", encoding="utf-8")
    cache = cache_path(folder / ".cache", url)
    cache.parent.mkdir(parents=True)
    cache.write_text(article_html, encoding="utf-8")
    assert main(["run", str(folder), "--dry-run"]) == 0
    assert (folder / "output" / "voice.md").exists()
    assert "editor must review" in capsys.readouterr().out


def test_full_run_requires_api_key(leader_folder):
    folder, fake_fetch = leader_folder
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        run(folder, fetcher=fake_fetch)


def test_full_run_with_fake_model_retries_and_flags(leader_folder):
    folder, fake_fetch = leader_folder
    good = json.dumps({"text": GOOD, "claims": GOOD_CLAIMS})
    bad = json.dumps({"text": GOOD.replace("Since then we", "Since then \u2014 we"), "claims": GOOD_CLAIMS})
    replies = iter([good, bad, good, bad, bad])  # draft1 ok; draft2 fixed on retry; draft3 flagged
    prompts = []

    def fake_complete(system, user):
        prompts.append(user)
        return next(replies)

    res = run(folder, fetcher=fake_fetch, completer=fake_complete, model="test-model")
    assert [d.attempts for d in res.drafts] == [1, 2, 2]
    assert [d.flagged for d in res.drafts] == [False, False, True]
    assert "previous draft broke these rules" in prompts[2]
    md = res.drafts_path.read_text(encoding="utf-8")
    assert "FOR EDITOR REVIEW" in md
    assert md.count("### Sources") == 3
    assert "FLAGGED" in md and "dash:" in md
    assert "Q1] quote:" in md and "https://news.example.test/dizon-ceo" in md
