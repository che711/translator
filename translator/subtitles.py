"""Чтение .srt: реплики без номеров, таймкодов, тегов и звуковых ремарок."""
import logging
import re
from pathlib import Path

TIMING_MARK = '-->'
BLOCK_SEPARATOR_RE = re.compile(r'\n\s*\n')
TAG_RE = re.compile(r'<[^>]+>|\{\\[^}]*\}')  # <i>…</i>, {\an8}
SOUND_RE = re.compile(r'\[[^\]]*\]')         # [ Faint Rumbling ] — ремарки для слабослышащих
SPACES_RE = re.compile(r'\s+')


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding='utf-8-sig')  # utf-8-sig заодно убирает BOM
    except UnicodeDecodeError:
        logging.warning(f'{path.name} не в UTF-8 — читаю как Windows-1252')
        return path.read_text(encoding='cp1252')


def clean_cue(text: str) -> str:
    text = TAG_RE.sub('', text)
    text = SOUND_RE.sub('', text)
    return SPACES_RE.sub(' ', text).strip()


def parse_srt(text: str) -> list[str]:
    """Реплики из текста .srt; многострочная реплика склеивается в одну строку."""
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    cues: list[str] = []
    for block in BLOCK_SEPARATOR_RE.split(text):
        lines = block.strip().split('\n')
        # Блок: номер, таймкод, текст. Текст — всё после строки с таймкодом,
        # поэтому реплика из одних цифр («1984») не путается с номером блока.
        for i, line in enumerate(lines):
            if TIMING_MARK in line:
                cue = clean_cue(' '.join(lines[i + 1:]))
                if any(ch.isalpha() for ch in cue):
                    cues.append(cue)
                break
    return cues


def read_subtitle_lines(path: Path) -> list[str]:
    return parse_srt(read_text(path))
