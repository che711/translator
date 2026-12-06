"""Словарь: уникальные слова из реплик и список уже известных слов."""
import re
from collections.abc import Iterable
from pathlib import Path

TOKEN_RE = re.compile(r"[\w']+")            # кандидаты в слова, вместе с цифрами — их отсеет WORD_RE
WORD_RE = re.compile(r"[a-z]+(?:'[a-z]+)*")  # только латиница, допускаются don't / you're
MIN_WORD_LENGTH = 2                          # однобуквенные (a, i) не учим
TRANSLATION_SEPARATOR = ' — '                # формат строк в words.txt: «word — перевод»


def extract_words(lines: Iterable[str]) -> list[str]:
    """Уникальные английские слова, без мусора, отсортированные."""
    words: set[str] = set()
    for line in lines:
        line = line.lower().replace('’', "'")  # типографский апостроф → обычный
        for token in TOKEN_RE.findall(line):
            token = token.strip("'")
            if not WORD_RE.fullmatch(token):  # числа и склейки с цифрами: 1950, 10th, 000square
                continue
            if token.endswith("'s"):  # притяжательное: earth's → earth, it's → it
                token = token[:-2]
            if len(token) >= MIN_WORD_LENGTH:
                words.add(token)
    return sorted(words)


def load_known_words(path: Path) -> set[str]:
    """Известные слова: по одному на строку, # — комментарий.

    Можно просто переносить строки из words.txt («word — перевод»): перевод отбрасывается.
    """
    if not path.exists():
        return set()
    known: set[str] = set()
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        word = line.split('#', 1)[0].split(TRANSLATION_SEPARATOR, 1)[0].strip().lower()
        if word:
            known.add(word)
    return known
