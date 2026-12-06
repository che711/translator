"""CLI: python -m translator "Movie.mkv" """
import argparse
import logging
import sys
from pathlib import Path

from .extract import format_streams, probe_subtitle_streams
from .pipeline import process

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='translator',
        description='Субтитры фильма → двуязычный диалог (dialogue.txt) и словарь (words.txt).',
    )
    parser.add_argument('input', type=Path, help='видео (.mkv, .mp4, …) или готовый .srt')
    parser.add_argument('-o', '--output-dir', type=Path, default=PROJECT_ROOT / 'output',
                        help='куда складывать результаты; для фильма создаётся своя папка (по умолчанию: output/)')
    parser.add_argument('-n', '--name', help='имя папки фильма (по умолчанию — имя входного файла)')
    parser.add_argument('-t', '--track', type=int,
                        help='номер дорожки субтитров, если нужная не выбирается сама (см. --list-tracks)')
    parser.add_argument('--list-tracks', action='store_true', help='показать дорожки субтитров и выйти')
    parser.add_argument('--source', default='en', help='язык фильма (по умолчанию: en)')
    parser.add_argument('--target', default='ru', help='язык перевода (по умолчанию: ru)')
    parser.add_argument('--known-words', type=Path, default=PROJECT_ROOT / 'known_words.txt',
                        help='слова, которые не попадут в words.txt (по умолчанию: known_words.txt)')
    parser.add_argument('--retranslate-with-deepl', action='store_true',
                        help='перевести заново через DeepL то, что в кэше переведено Argos (тратит лимит DeepL)')
    parser.add_argument('--cache', type=Path, default=PROJECT_ROOT / 'translations_cache.json',
                        help='общий кэш переводов (по умолчанию: translations_cache.json)')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

    try:
        if args.list_tracks:
            print(format_streams(probe_subtitle_streams(args.input)) or 'Дорожек субтитров нет')
            return 0
        movie_dir = process(
            args.input,
            args.output_dir,
            name=args.name,
            source=args.source,
            target=args.target,
            track=args.track,
            known_words_path=args.known_words,
            cache_path=args.cache,
            retranslate_with_deepl=args.retranslate_with_deepl,
        )
    except (RuntimeError, FileNotFoundError) as e:
        logging.error(e)
        return 1
    except KeyboardInterrupt:
        logging.error('Прервано. Уже переведённое сохранено в кэше — следующий запуск продолжит с того же места.')
        return 130

    logging.info(f'Готово: {movie_dir}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
