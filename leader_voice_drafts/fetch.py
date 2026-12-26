"""Fetch source URLs and extract readable article text.

Fetched HTML is cached in ``<leader>/.cache`` so reruns (and tests) can work
offline. Failures are logged and skipped, never fatal.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger("leader_voice_drafts")

USER_AGENT = (
    "Mozilla/5.0 (compatible; leader-voice-drafts/0.1; editorial research tool)"
)

Fetcher = Callable[[str], str]


@dataclass
class SourceDoc:
    url: str
    title: str
    text: str


def http_fetch(url: str, timeout: float = 20.0) -> str:
    """Download a URL and return its HTML. Raises on HTTP errors."""
    import requests

    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    resp.raise_for_status()
    return resp.text


def cache_path(cache_dir: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return cache_dir / f"{digest}.html"


def get_html(url: str, cache_dir: Optional[Path], fetcher: Fetcher = http_fetch) -> str:
    """Return HTML for ``url``, reading the cache first and filling it after."""
    if cache_dir is not None:
        path = cache_path(cache_dir, url)
        if path.exists():
            log.info("cache hit: %s", url)
            return path.read_text(encoding="utf-8")
    html = fetcher(url)
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path(cache_dir, url).write_text(html, encoding="utf-8")
    return html


def _title_from_html(html: str) -> str:
    try:
        import lxml.html

        tree = lxml.html.fromstring(html)
        for xp in ("//meta[@property='og:title']/@content", "//title/text()", "//h1//text()"):
            found = tree.xpath(xp)
            if found:
                return " ".join(str(found[0]).split())
    except Exception:  # pragma: no cover - defensive
        pass
    return ""


def _html_to_paragraphs(html: str) -> str:
    import lxml.html

    tree = lxml.html.fromstring(html)
    for bad in tree.xpath("//script|//style|//nav|//footer|//header|//aside"):
        bad.drop_tree()
    paras = []
    for node in tree.xpath("//p|//h1|//h2|//h3|//blockquote|//li"):
        txt = " ".join(node.text_content().split())
        if txt:
            paras.append(txt)
    return "\n\n".join(paras)


def extract_text(html: str, url: str = "") -> str:
    """Extract main readable text. trafilatura first, readability-lxml second,
    plain lxml paragraphs last. Returns "" when nothing readable is found."""
    text = ""
    try:
        import trafilatura

        text = trafilatura.extract(
            html, url=url or None, include_comments=False, include_tables=False,
            favor_recall=True,
        ) or ""
    except Exception as exc:  # pragma: no cover - depends on library internals
        log.warning("trafilatura failed for %s: %s", url, exc)
    if len(text) < 200:
        try:
            from readability import Document

            summary_html = Document(html).summary(html_partial=True)
            alt = _html_to_paragraphs(summary_html)
            if len(alt) > len(text):
                text = alt
        except Exception as exc:
            log.warning("readability failed for %s: %s", url, exc)
    if len(text) < 200:
        try:
            alt = _html_to_paragraphs(html)
            if len(alt) > len(text):
                text = alt
        except Exception as exc:
            log.warning("lxml fallback failed for %s: %s", url, exc)
    return text.strip()


def read_sources_file(path: Path) -> list[str]:
    urls = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            urls.append(line)
    return urls


def load_sources(
    urls: list[str], cache_dir: Optional[Path], fetcher: Fetcher = http_fetch
) -> tuple[list[SourceDoc], list[tuple[str, str]]]:
    """Fetch and extract every URL. Returns (docs, failures)."""
    docs: list[SourceDoc] = []
    failures: list[tuple[str, str]] = []
    for url in urls:
        try:
            html = get_html(url, cache_dir, fetcher)
        except Exception as exc:
            log.warning("SKIP fetch failed: %s (%s)", url, exc)
            failures.append((url, f"fetch failed: {exc}"))
            continue
        text = extract_text(html, url)
        if not text:
            log.warning("SKIP no readable text: %s", url)
            failures.append((url, "no readable text"))
            continue
        docs.append(SourceDoc(url=url, title=_title_from_html(html), text=text))
        log.info("extracted %d chars from %s", len(text), url)
    return docs, failures
