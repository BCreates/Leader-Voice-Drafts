"""Command line: python -m leader_voice_drafts run leaders/<slug> [--dry-run]"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional

from .pipeline import load_dotenv, run


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="leader_voice_drafts",
        description="Draft 3 LinkedIn posts in a leader's voice from public sources, for editor review.",
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="process one leader folder")
    r.add_argument("leader_dir", type=Path, help="e.g. leaders/example")
    r.add_argument("--dry-run", action="store_true", help="extract and write voice.md only, no API calls")
    r.add_argument("--model", default=None, help="OpenAI model (default: $LVD_MODEL or gpt-4o-mini)")
    r.add_argument("--out", type=Path, default=None, help="output folder (default: <leader_dir>/output)")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    load_dotenv()
    try:
        res = run(args.leader_dir, dry_run=args.dry_run, model=args.model, out_dir=args.out)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"voice:  {res.voice_path}")
    if res.drafts_path:
        flagged = sum(d.flagged for d in res.drafts)
        print(f"drafts: {res.drafts_path} ({flagged} flagged)")
    print("Reminder: an editor must review and approve every draft before posting.")
    return 0
