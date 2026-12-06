from pathlib import Path

from translator.vocabulary import extract_words, load_known_words


def test_extract_words_filters_junk() -> None:
    lines = ["Earth's 350,000square km in the 1960s.", "Don't! You're 10th.", 'I a it’s']
    assert extract_words(lines) == ["don't", 'earth', 'in', 'it', 'km', 'the', "you're"]


def test_extract_words_ignores_cyrillic() -> None:
    assert extract_words(['Hello — Привет']) == ['hello']


def test_extract_words_strips_quotes_around_word() -> None:
    assert extract_words(["'quoted'"]) == ['quoted']


def test_load_known_words(tmp_path: Path) -> None:
    path = tmp_path / 'known.txt'
    path.write_text('# комментарий\nHello\nworld — мир\n\nthe  # артикль\n', encoding='utf-8')
    assert load_known_words(path) == {'hello', 'world', 'the'}


def test_load_known_words_missing_file(tmp_path: Path) -> None:
    assert load_known_words(tmp_path / 'nope.txt') == set()
