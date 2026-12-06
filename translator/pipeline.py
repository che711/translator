"""Полный цикл для одного фильма: субтитры → dialogue.txt + words.txt в отдельной папке."""
import logging
import shutil
from pathlib import Path

from .extract import extract_subtitles
from .subtitles import read_subtitle_lines
from .translation import Translator
from .vocabulary import TRANSLATION_SEPARATOR, extract_words, load_known_words

DIALOGUE_FILE = 'dialogue.txt'
WORDS_FILE = 'words.txt'


def write_dialogue(path: Path, originals: list[str], translations: list[str]) -> None:
    blocks = [f'{original}\n— {translated}' for original, translated in zip(originals, translations)]
    path.write_text('\n\n'.join(blocks) + '\n', encoding='utf-8')


def write_words(path: Path, words: list[str], translations: list[str]) -> None:
    path.write_text(
        ''.join(f'{word}{TRANSLATION_SEPARATOR}{translation}\n' for word, translation in zip(words, translations)),
        encoding='utf-8',
    )


def prepare_subtitles(input_path: Path, srt_path: Path, source: str, track: int | None) -> None:
    if input_path.suffix.lower() == '.srt':
        if input_path.resolve() != srt_path.resolve():
            shutil.copyfile(input_path, srt_path)
        return
    if srt_path.exists() and track is None:
        logging.info(f'Субтитры уже извлечены ранее: {srt_path}')
        return
    stream = extract_subtitles(input_path, srt_path, language=source, track=track)
    logging.info(f'Извлечена дорожка {stream.describe()}')


def process(
    input_path: Path,
    output_root: Path,
    *,
    name: str | None = None,
    source: str = 'en',
    target: str = 'ru',
    track: int | None = None,
    known_words_path: Path | None = None,
    cache_path: Path | None = None,
    retranslate_with_deepl: bool = False,
) -> Path:
    """Обрабатывает видео или готовый .srt; возвращает папку с результатами."""
    if not input_path.exists():
        raise FileNotFoundError(f'Файл не найден: {input_path}')

    movie_dir = output_root / (name or input_path.stem)
    movie_dir.mkdir(parents=True, exist_ok=True)
    srt_path = movie_dir / f'subtitles.{source}.srt'
    prepare_subtitles(input_path, srt_path, source, track)

    lines = read_subtitle_lines(srt_path)
    if not lines:
        raise RuntimeError(f'В {srt_path} не нашлось ни одной реплики')
    logging.info(f'Реплик: {len(lines)}')

    translator = Translator(source, target, cache_path, retranslate_with_deepl)
    write_dialogue(movie_dir / DIALOGUE_FILE, lines, translator.translate_all(lines))

    all_words = extract_words(lines)
    known = load_known_words(known_words_path) if known_words_path else set[str]()
    words = [word for word in all_words if word not in known]
    logging.info(f'Слов: {len(all_words)}, из них уже известных: {len(all_words) - len(words)}')
    write_words(movie_dir / WORDS_FILE, words, translator.translate_all(words))

    return movie_dir
