# leader-voice-drafts

![Leader Voice Drafts](docs/social-preview.png)

Turns public material about a family business leader into **3 LinkedIn post drafts in that leader's own voice**, for a human editor to review. Nothing is ever posted automatically.

## Setup in 3 steps

1. **Install** (Python 3.11 or newer):
   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Add your OpenAI key** (only needed for real drafts, not for `--dry-run`):
   ```bash
   cp .env.example .env   # then put your key after OPENAI_API_KEY=
   ```
3. **Run it** on a leader folder:
   ```bash
   python -m leader_voice_drafts run leaders/example --dry-run   # voice.md only, no API calls
   python -m leader_voice_drafts run leaders/example             # voice.md + drafts.md
   ```

Results land in `leaders/<slug>/output/` (git ignored). An editor then reviews `drafts.md`.

## Leader folder

```
leaders/<slug>/
  sources.txt   one public URL per line (# for comments)
  notes.md      optional editor facts
```

`notes.md` fields (separate several values with `;`):

| Field | Use |
|---|---|
| `Name:` | Leader's full name (defaults to the folder slug) |
| `Aliases:` | Other ways articles name them, e.g. `Franco Soberano; Jose Franco` |
| `Company:` | Company names, e.g. `Cebu Landmasters; CLI` |
| `Exclude:` | People whose names overlap the leader's (a parent, a namesake), so their quotes are not attributed to the leader |
| `Role:` | Current role (becomes a fact, source `notes.md`) |
| `- bullet` | Each bullet is a verified editor fact (source `notes.md`) |

HTML comments in `notes.md` are ignored.

## What it does

1. Fetches each URL and extracts readable text (trafilatura, then readability-lxml, then plain paragraphs). Failed or empty pages are skipped and logged in `output/run.log`. Fetched HTML is cached in `leaders/<slug>/.cache/` so reruns work offline.
2. Extracts the leader's direct quotes (with attribution rules for "he said", follow-up quotes and excluded names), key facts (role, milestones, numbers) and topics. Every item keeps its source URL. Saved to `output/evidence.json`.
3. Writes `output/voice.md`: tone, sentence length, repeated words, topics, up to 5 sample quotes with sources, all facts, and skipped sources.
4. Generates 3 drafts (milestone story, lesson learned, thank you to team or city), 120 to 200 words, first person, via the OpenAI API. Model: `--model`, else `LVD_MODEL`, else `gpt-4o-mini`. The key is read only from `OPENAI_API_KEY`.
5. Writes `output/drafts.md`: each draft with its status and a **Sources** list mapping every claim to the quote or fact (and URL) behind it.

## Rules (enforced by `rules.check_draft`)

- Only facts from sources or notes: every number must appear in the evidence, and every claim must cite a valid evidence id.
- No dashes of any kind in prose: en dash, em dash, other dash characters, or a hyphen used as a dash (spaced, doubled, numeric range). Hyphenated compound words are allowed.
- Numbers in digits (number words like "forty" are rejected; "one" is allowed because it is usually a pronoun).
- No emoji. At most 2 hashtags.
- No "game changer" or "let's dive in".
- The first sentence has a specific moment or number.
- The post ends with a question (before hashtags).

A draft that fails is retried once with the problems fed back. If it still fails, it is marked **FLAGGED** in `drafts.md` with the list of problems.

The checks are mechanical. They catch rule breaks; they do not prove a sentence is true. That is the editor's job.

## Tests

```bash
pytest
```

Tests never touch the network (sockets are blocked) and never call the API: extraction runs on a saved HTML fixture, generation uses a fake model.

## License

MIT, see `LICENSE`.
