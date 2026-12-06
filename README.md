# 🎬 translator

> Learn English through movies and TV shows — extract subtitles from any video, get a bilingual dialogue, and build your personal vocabulary list with translations.

Watch a series in English → pull out every word you didn't know → get translations → repeat. That's the idea.

---

## Quick start

```bash
pip install -r requirements.txt
python -m translator "path/to/Movie (2009).mkv"
```

Results appear in `output/Movie (2009)/`.

---

## How it works

One command does everything:

1. **Extracts subtitles** from the video (`.mkv`, `.mp4`, … — anything `ffmpeg` reads). The English track is picked automatically by its language tag; tracks without a tag are checked by content. Image-based subtitles (PGS/VobSub) can't be extracted as text.
2. **Translates every line** and writes a bilingual `dialogue.txt`. Tags (`<i>`) and sound descriptions (`[ Music ]`) are removed.
3. **Builds a vocabulary list** `words.txt`: unique English words, sorted, each with a translation. Numbers, single letters and fragments like `10th` are skipped; possessive `'s` is removed (`earth's` → `earth`); contractions like `don't` are kept. Words from `known_words.txt` are left out.

### Output

```text
output/
└── Movie (2009)/
    ├── subtitles.en.srt   # extracted subtitle track
    ├── dialogue.txt       # original lines + translation
    └── words.txt          # vocabulary: word — translation
```

Each movie gets its own folder, so results never overwrite each other. `output/` is git-ignored.

### Example

`dialogue.txt`:

```text
A wise human.
— Мудрый человек.
```

`words.txt`:

```text
don't — не
human — человек
planet — планета
wise — мудрый
```

---

## Usage

```bash
python -m translator VIDEO_OR_SRT [options]
```

| Option | Description |
| --- | --- |
| `--list-tracks` | Show subtitle tracks in the video and exit |
| `-t N`, `--track N` | Use subtitle track `N` (from `--list-tracks`) if the right one isn't picked automatically |
| `-n NAME`, `--name NAME` | Movie folder name (default: input file name) |
| `-o DIR`, `--output-dir DIR` | Where movie folders are created (default: `output/`) |
| `--known-words FILE` | Words to exclude from `words.txt` (default: `known_words.txt`) |
| `--cache FILE` | Shared translation cache (default: `translations_cache.json`) |
| `--retranslate-with-deepl` | Re-translate with DeepL everything the cache got from Argos (spends the DeepL quota) |
| `--source`, `--target` | Languages (default: `en` → `ru`) |

The input can also be a ready `.srt` file — then extraction is skipped.

### Known words

`known_words.txt` lists words you already know — one per line, `#` starts a comment. You can move whole lines from `words.txt` there (`word — translation`): the translation part is ignored. On the next run those words won't appear in `words.txt`.

### Translation cache

Every translated line and word is stored in `translations_cache.json`, shared by all movies. Re-running a movie takes a fraction of a second, and a new movie only spends the DeepL quota on lines and words that haven't been seen before. If a run is interrupted, already translated batches are kept.

Translations made by Argos stay in the cache as they are, so the DeepL quota isn't spent without asking. To replace them with DeepL translations, run with `--retranslate-with-deepl` (this spends the DeepL quota).

---

## Requirements

- Python 3.10+
- [ffmpeg](https://ffmpeg.org/) (`ffmpeg` and `ffprobe` must be in `PATH`)
- Python dependencies:

```bash
pip install -r requirements.txt
```

`requirements.txt` pulls the CPU-only build of PyTorch (needed by Argos Translate) to avoid a multi-GB CUDA download.

Optionally, `pip install -e .` installs a `translator` command, so you can run `translator movie.mkv` from anywhere.

---

## Translation backends

| Backend | When it is used | Limits |
| --- | --- | --- |
| [DeepL API Free](https://www.deepl.com/pro-api) | Default, if `DEEPL_AUTH_KEY` is set | Depends on the account — check **Account → API usage** (e.g. 1,000,000 characters lifetime). One movie ≈ 50,000 |
| [Argos Translate](https://github.com/argosopentech/argos-translate) | DeepL quota exhausted, or no key configured | None — runs offline; the EN→RU model (~100 MB) is downloaded automatically on first use |

The switch happens automatically: if DeepL reports the quota is exceeded, the remaining text is translated with Argos.

### Getting a DeepL API key

1. Sign up for **DeepL API Free** at <https://www.deepl.com/pro-api> (choose the *Free* plan — a card is required for identity verification, but you are not charged).
2. Open **Account → API Keys** (<https://www.deepl.com/your-account/keys>) and copy the key. Free-plan keys end with `:fx`.
3. Put the key into a `.env` file in the project root (it is git-ignored):

```bash
cp .env.example .env
# then edit .env:
DEEPL_AUTH_KEY=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx:fx
```

Without a key everything still works, using Argos Translate only.

---

## Project structure

```text
translator/
├── __main__.py      # command-line interface
├── pipeline.py      # full run for one movie
├── extract.py       # ffprobe/ffmpeg: find and extract the subtitle track
├── subtitles.py     # .srt parsing
├── vocabulary.py    # word extraction, known words
└── translation.py   # DeepL → Argos, translation cache
tests/               # pytest
```

Run the tests:

```bash
pip install pytest
pytest
```

---

## License

[GPL-3.0](LICENSE)
