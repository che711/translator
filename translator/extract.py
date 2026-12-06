"""Извлечение дорожки субтитров из видео (.mkv, .mp4, …) через ffprobe/ffmpeg."""
import json
import logging
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .subtitles import read_subtitle_lines

# Текстовые форматы; остальные (hdmv_pgs_subtitle, dvd_subtitle, …) — картинки, в текст их не извлечь
TEXT_CODECS = {'subrip', 'srt', 'ass', 'ssa', 'mov_text', 'webvtt', 'text'}
# ffprobe отдаёт трёхбуквенные коды ISO 639-2, а в CLI язык задаётся двухбуквенным
ISO_639_2 = {
    'en': {'eng'}, 'ru': {'rus'}, 'de': {'deu', 'ger'}, 'fr': {'fra', 'fre'},
    'es': {'spa'}, 'it': {'ita'}, 'uk': {'ukr'},
}
UNDEFINED_LANGUAGES = {None, '', 'und'}
MIN_LATIN_SHARE = 0.8  # доля латиницы, начиная с которой неразмеченная дорожка считается английской


@dataclass(frozen=True)
class SubtitleStream:
    number: int            # номер среди дорожек субтитров — его указывают в --track
    index: int             # номер потока в файле — для ffmpeg -map
    codec: str
    language: str | None   # как в файле: eng, rus, und…
    title: str | None

    @property
    def is_text(self) -> bool:
        return self.codec in TEXT_CODECS

    def describe(self) -> str:
        text = f'#{self.number}: {self.language or "und"}, {self.codec}'
        if self.title:
            text += f' «{self.title}»'
        if not self.is_text:
            text += ' (картинки — не извлекается)'
        return text


def _run(cmd: list[str]) -> str:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise RuntimeError(f'{cmd[0]} не найден — установите ffmpeg (https://ffmpeg.org)') from None
    if result.returncode != 0:
        raise RuntimeError(f'{cmd[0]} завершился с ошибкой: {result.stderr.strip()}')
    return result.stdout


def parse_ffprobe_output(output: str) -> list[SubtitleStream]:
    streams: list[SubtitleStream] = []
    for number, stream in enumerate(json.loads(output).get('streams', [])):
        tags = stream.get('tags') or {}
        streams.append(SubtitleStream(
            number=number,
            index=int(stream['index']),
            codec=stream.get('codec_name', ''),
            language=tags.get('language'),
            title=tags.get('title'),
        ))
    return streams


def probe_subtitle_streams(video: Path) -> list[SubtitleStream]:
    output = _run([
        'ffprobe', '-v', 'error', '-select_streams', 's',
        '-show_entries', 'stream=index,codec_name:stream_tags=language,title',
        '-of', 'json', str(video),
    ])
    return parse_ffprobe_output(output)


def extract_stream(video: Path, stream: SubtitleStream, output: Path) -> None:
    if not stream.is_text:
        raise RuntimeError(f'Дорожку {stream.describe()} нельзя извлечь как текст')
    _run(['ffmpeg', '-y', '-v', 'error', '-i', str(video), '-map', f'0:{stream.index}', '-c:s', 'srt', str(output)])


def language_matches(tag: str | None, language: str) -> bool:
    if tag is None or tag in UNDEFINED_LANGUAGES:
        return False
    tag = tag.lower()
    return tag == language or tag in ISO_639_2.get(language, set())


def latin_share(lines: list[str]) -> float:
    letters = [ch for line in lines for ch in line if ch.isalpha()]
    if not letters:
        return 0.0
    return sum('a' <= ch.lower() <= 'z' for ch in letters) / len(letters)


def _pick_by_content(video: Path, candidates: list[SubtitleStream], output: Path) -> SubtitleStream | None:
    """Среди дорожек без языка выбирает самую «латинскую» — для английского этого достаточно."""
    best: tuple[float, SubtitleStream, Path] | None = None
    with tempfile.TemporaryDirectory() as tmp_dir:
        for stream in candidates:
            path = Path(tmp_dir) / f'{stream.number}.srt'
            extract_stream(video, stream, path)
            share = latin_share(read_subtitle_lines(path))
            logging.info(f'Дорожка {stream.describe()}: латиница {share:.0%}')
            if best is None or share > best[0]:
                best = (share, stream, path)
        if best is None or best[0] < MIN_LATIN_SHARE:
            return None
        shutil.copyfile(best[2], output)
        return best[1]


def format_streams(streams: list[SubtitleStream]) -> str:
    return '\n'.join(f'  {s.describe()}' for s in streams)


def extract_subtitles(video: Path, output: Path, language: str = 'en', track: int | None = None) -> SubtitleStream:
    """Извлекает дорожку субтитров на нужном языке (или указанную через track) в .srt."""
    streams = probe_subtitle_streams(video)
    if not streams:
        raise RuntimeError(f'В {video.name} нет дорожек субтитров')

    if track is not None:
        if not 0 <= track < len(streams):
            raise RuntimeError(f'Дорожки #{track} нет. Дорожки в файле:\n{format_streams(streams)}')
        extract_stream(video, streams[track], output)
        return streams[track]

    text_streams = [s for s in streams if s.is_text]
    tagged = [s for s in text_streams if language_matches(s.language, language)]
    if tagged:
        # «forced» — только надписи и иностранная речь, в них почти нет реплик
        stream = sorted(tagged, key=lambda s: 'forced' in (s.title or '').lower())[0]
        extract_stream(video, stream, output)
        return stream

    untagged = [s for s in text_streams if s.language in UNDEFINED_LANGUAGES]
    if untagged and language == 'en':
        stream = _pick_by_content(video, untagged, output)
        if stream is not None:
            return stream

    raise RuntimeError(
        f'Не нашёл текстовую дорожку на языке «{language}». Дорожки в файле:\n{format_streams(streams)}\n'
        'Укажите нужную через --track N'
    )
