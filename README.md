# 🎬 translator

> Learn English through movies and TV shows — extract subtitles from any video, get a bilingual dialogue, and build your personal vocabulary list with translations.

Watch a series in English → pull out every word you didn't know → get translations → repeat. That's the idea.

---

## How it works

The pipeline has two steps:

**Step 1 — Extract subtitles from a video file** (`subtitle_mp4.py`)  
Uses `ffprobe` to detect subtitle tracks inside an `.mkv` or `.mp4` file, then extracts each track as a separate `.srt` file via `ffmpeg`.

**Step 2 — Translate subtitles and collect vocabulary** (`text_from_subtitle.py`)  
Reads the `.srt` file, translates each line from English to Russian (DeepL API Free, with automatic fallback to offline Argos Translate when the DeepL quota runs out), and saves the bilingual dialogue to `dialogue.txt`. Then extracts all unique words from the original English subtitles (skipping numbers, single letters and fragments like `10th`; possessive `'s` is removed, contractions like `don't` are kept), sorts them alphabetically, translates each one, and saves them to `translated_words.txt`.

---

## Output files

| File | Description |
|---|---|
| `subtitles/subtitle_N_lang.srt` | Extracted subtitle tracks |
| `dialogue.txt` | Original lines + Russian translation |
| `translated_words.txt` | Word-by-word EN → RU dictionary |

---

## Requirements

- Python 3.8+
- [ffmpeg](https://ffmpeg.org/) (must be available in `PATH`)
- Python dependencies:

```bash
pip install -r requirements.txt
```

`requirements.txt` pulls the CPU-only build of PyTorch (needed by Argos Translate) to avoid a multi-GB CUDA download.

---

## Translation backends

| Backend | When it is used | Limits |
|---|---|---|
| [DeepL API Free](https://www.deepl.com/pro-api) | Default, if `DEEPL_AUTH_KEY` is set | 500,000 characters / month (one movie ≈ 50,000) |
| [Argos Translate](https://github.com/argosopentech/argos-translate) | DeepL quota exhausted, or no key configured | None — runs offline; the EN→RU model (~100 MB) is downloaded automatically on first use |

The switch happens automatically: if DeepL reports the quota is exceeded, the remaining text is translated with Argos.

### Getting a DeepL API key

1. Sign up for **DeepL API Free** at https://www.deepl.com/pro-api (choose the *Free* plan — a card is required for identity verification, but you are not charged).
2. Open **Account → API Keys** (https://www.deepl.com/your-account/keys) and copy the key. Free-plan keys end with `:fx`.
3. Put the key into a `.env` file in the project root (it is git-ignored):

```bash
cp .env.example .env
# then edit .env:
DEEPL_AUTH_KEY=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx:fx
```

Without a key the script still works, using Argos Translate only.

---

## Usage

### 1. Extract subtitles

Edit the path to your video file in `subtitle_mp4.py`:

```python
extract_subtitles_from_mp4("path/to/your/movie.mkv", output_dir="subtitles")
```

Then run:

```bash
python subtitle_mp4.py
```

Subtitle files will appear in the `subtitles/` folder.

### 2. Translate and build vocabulary

Edit the path to the extracted `.srt` file in `text_from_subtitle.py`:

```python
srt_path = "./subtitles/subtitle_3_und.srt"
extract_subtitle_text_with_translation(srt_path, "./dialogue.txt")
extract_unique_words(srt_path, "./translated_words.txt")
```

Then run:

```bash
python text_from_subtitle.py
```

---

## Example

Input subtitle line:
```
You gotta go. Right now.
```

`dialogue.txt` output:
```
You gotta go. Right now.
— Тебе нужно идти. Прямо сейчас.
```

`translated_words.txt` output:
```
gotta — нужно
go — идти
now — сейчас
right — правый / сейчас
you — ты
```

---

## License

[GPL-3.0](LICENSE)