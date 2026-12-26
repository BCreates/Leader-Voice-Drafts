# AGENTS.md

Instructions for any AI agent or automation working in this repository.

## The editor review rule (non negotiable)

- Every draft this tool produces is a **draft for a human editor**. An editor must read it, check each claim against its source in the Sources list, edit as needed, and approve it before it is published.
- **Never post, schedule, or send a draft** to LinkedIn or any other channel. Do not add code that publishes, and do not wire this tool to a posting API.
- Do not remove or weaken the "FOR EDITOR REVIEW" banner in `drafts.md`, the FLAGGED status, or the Sources lists.
- Flagged drafts stay flagged. Do not hide them or silently regenerate until they pass.

## Content rules

- Drafts may use only facts and quotes from the fetched public sources and the editor's `notes.md`. Never add facts from model knowledge.
- The post-check in `leader_voice_drafts/rules.py` is the source of truth for style rules. If you change a rule, update its tests in `tests/test_rules.py` in the same change.

## Secrets and network

- Read the OpenAI key only from the `OPENAI_API_KEY` environment variable (or `.env`, which is git ignored). Never hardcode or commit a key.
- Tests must run offline: no network, no API calls. Use fixtures and fakes.

## Working here

- Run `pytest` before every commit; all tests must pass.
- Outputs (`leaders/*/output/`) and the fetch cache (`leaders/*/.cache/`) are not committed.
