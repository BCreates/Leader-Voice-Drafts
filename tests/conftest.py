import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FIXTURES = Path(__file__).resolve().parent / "fixtures"

LEADER_NOTES = """# Editor notes (test)
Name: Lucia Dizon
Aliases: Lucia; Dizon
Company: Dizon Bakeshop Corp.; Dizon Bakeshop
Exclude: Ramon Dizon; Mr. Dizon
Role: President and CEO of Dizon Bakeshop
- Dizon Bakeshop turned 35 in 2026
"""


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Every test runs offline: any socket connection attempt fails loudly."""
    def guard(*args, **kwargs):
        raise RuntimeError("network access is blocked in tests")
    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.fixture
def article_html():
    return (FIXTURES / "article.html").read_text(encoding="utf-8")


@pytest.fixture
def leader_folder(tmp_path, article_html):
    """A leader folder whose one URL is served from a fake fetcher, plus a
    second URL that fails, to exercise skip-and-log."""
    folder = tmp_path / "leaders" / "lucia-dizon"
    folder.mkdir(parents=True)
    (folder / "sources.txt").write_text(
        "# test sources\nhttps://news.example.test/dizon-ceo\nhttps://broken.example.test/404\n",
        encoding="utf-8",
    )
    (folder / "notes.md").write_text(LEADER_NOTES, encoding="utf-8")

    def fake_fetch(url):
        if "dizon-ceo" in url:
            return article_html
        raise IOError("404 Not Found")

    return folder, fake_fetch
