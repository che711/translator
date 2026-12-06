from pathlib import Path

import pytest

from translator import pipeline

SRT = """1
00:00:01,000 --> 00:00:02,000
The planet is alive.

2
00:00:03,000 --> 00:00:04,000
[ Music ] The planet's water.
"""


class FakeTranslator:
    def __init__(self, source: str, target: str, cache_path: Path | None, retranslate_with_deepl: bool) -> None:
        pass

    def translate_all(self, texts: list[str]) -> list[str]:
        return [f'RU({t})' for t in texts]


def test_process_srt(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(pipeline, 'Translator', FakeTranslator)
    srt = tmp_path / 'Some Movie.srt'
    srt.write_text(SRT, encoding='utf-8')
    known = tmp_path / 'known.txt'
    known.write_text('the\nis — является\n', encoding='utf-8')

    movie_dir = pipeline.process(srt, tmp_path / 'output', known_words_path=known)

    assert movie_dir == tmp_path / 'output' / 'Some Movie'
    assert (movie_dir / 'subtitles.en.srt').read_text(encoding='utf-8') == SRT
    assert (movie_dir / 'dialogue.txt').read_text(encoding='utf-8') == (
        'The planet is alive.\n— RU(The planet is alive.)\n\n'
        "The planet's water.\n— RU(The planet's water.)\n"
    )
    assert (movie_dir / 'words.txt').read_text(encoding='utf-8') == (
        'alive — RU(alive)\nplanet — RU(planet)\nwater — RU(water)\n'
    )


def test_custom_name_and_missing_input(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        pipeline.process(tmp_path / 'nope.mkv', tmp_path, name='X')
