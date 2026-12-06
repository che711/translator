import re
import logging

from translation import translate_all

TOKEN_RE = re.compile(r"[\w']+")               # кандидаты в слова, вместе с цифрами — их отсеет WORD_RE
WORD_RE = re.compile(r"[a-z]+(?:'[a-z]+)*")     # только латиница, допускаются don't / you're
MIN_WORD_LENGTH = 2                              # однобуквенные (a, i) не учим


def read_subtitle_lines(srt_path: str) -> list[str]:
    with open(srt_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    originals: list[str] = []
    buffer: list[str] = []
    for line in lines:
        line = line.strip()
        if not line or line.isdigit() or '-->' in line:
            if buffer:
                originals.append(' '.join(buffer))
                buffer = []
            continue
        buffer.append(line)

    if buffer:
        originals.append(' '.join(buffer))

    return originals


def extract_subtitle_text_with_translation(srt_path: str, output_path: str) -> None:
    originals = read_subtitle_lines(srt_path)
    logging.info(f'Прочитано {len(originals)} реплик из {srt_path}')

    translations = translate_all(originals)

    # Запись в файл (только после успешного перевода, чтобы не затереть старый результат)
    blocks = [f'{original}\n— {translated}' for original, translated in zip(originals, translations)]
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n\n'.join(blocks))


def extract_words(text: str) -> list[str]:
    """Уникальные английские слова из текста, без мусора, отсортированные."""
    text = text.lower().replace('’', "'")  # типографский апостроф → обычный
    words: set[str] = set()
    for token in TOKEN_RE.findall(text):
        token = token.strip("'")
        if not WORD_RE.fullmatch(token):  # числа и склейки с цифрами: 1950, 10th, 000square
            continue
        if token.endswith("'s"):  # притяжательное: earth's → earth, it's → it
            token = token[:-2]
        if len(token) >= MIN_WORD_LENGTH:
            words.add(token)
    return sorted(words)


def extract_unique_words(srt_path: str, output_path: str) -> None:
    # Берём слова из исходных субтитров, а не из dialogue.txt, где есть ещё и перевод
    words = extract_words('\n'.join(read_subtitle_lines(srt_path)))
    logging.info(f'Найдено {len(words)} уникальных слов')

    translations = translate_all(words)

    with open(output_path, 'w', encoding='utf-8') as f:
        for en, ru in zip(words, translations):
            f.write(f"{en} — {ru}\n")


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    srt_path = "./subtitles/subtitle_1_und.srt"
    extract_subtitle_text_with_translation(srt_path, "./dialogue.txt")
    extract_unique_words(srt_path, "./translated_words.txt")
