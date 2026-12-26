"""End-to-end run for one leader folder."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .extract import Evidence, build_evidence, load_leader
from .fetch import Fetcher, http_fetch, load_sources, read_sources_file
from .generate import DEFAULT_MODEL, Completer, Draft, generate_all, openai_completer
from .report import render_drafts_md
from .voice import render_voice_md, voice_profile

log = logging.getLogger("leader_voice_drafts")


@dataclass
class RunResult:
    out_dir: Path
    evidence: Evidence
    voice_path: Path
    drafts_path: Optional[Path]
    drafts: list[Draft]


def _setup_log(out_dir: Path) -> logging.Handler:
    out_dir.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(out_dir / "run.log", mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    return handler


def load_dotenv(path: Path = Path(".env")) -> None:
    """Minimal .env loader (KEY=VALUE lines); never overrides real env vars."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def run(
    leader_dir: Path,
    dry_run: bool = False,
    model: Optional[str] = None,
    fetcher: Fetcher = http_fetch,
    completer: Optional[Completer] = None,
    out_dir: Optional[Path] = None,
) -> RunResult:
    leader_dir = Path(leader_dir)
    sources = leader_dir / "sources.txt"
    if not sources.exists():
        raise FileNotFoundError(f"{sources} not found")
    out_dir = Path(out_dir) if out_dir else leader_dir / "output"
    handler = _setup_log(out_dir)
    try:
        leader, bullets = load_leader(leader_dir)
        urls = read_sources_file(sources)
        log.info("leader=%s urls=%d dry_run=%s", leader.name, len(urls), dry_run)
        docs, failures = load_sources(urls, leader_dir / ".cache", fetcher)
        ev = build_evidence(docs, leader, bullets, failures)
        (out_dir / "evidence.json").write_text(json.dumps(ev.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        profile = voice_profile(ev)
        voice_path = out_dir / "voice.md"
        voice_path.write_text(render_voice_md(ev, profile), encoding="utf-8")
        log.info("wrote %s (%d quotes, %d facts)", voice_path, len(ev.quotes), len(ev.facts))
        if dry_run:
            return RunResult(out_dir, ev, voice_path, None, [])
        use_model = model or os.environ.get("LVD_MODEL") or DEFAULT_MODEL
        complete = completer or openai_completer(use_model)
        drafts = generate_all(ev, profile, complete)
        drafts_path = out_dir / "drafts.md"
        drafts_path.write_text(render_drafts_md(drafts, ev, use_model), encoding="utf-8")
        log.info("wrote %s (%d flagged)", drafts_path, sum(d.flagged for d in drafts))
        return RunResult(out_dir, ev, voice_path, drafts_path, drafts)
    finally:
        log.removeHandler(handler)
        handler.close()
