from pathlib import Path

from translator.subtitles import parse_srt, read_subtitle_lines

SRT = """1
00:00:01,000 --> 00:00:02,000
[ Faint Rumbling ]

2
00:00:03,000 --> 00:00:04,000
[ Woman Narrating ] Listen to me,
<i>please.</i>

3
00:00:05,000 --> 00:00:06,000
1984

4
00:00:07,000 --> 00:00:08,000
{\\an8}Year 1984.
"""


def test_parse_srt_cleans_and_joins_cues() -> None:
    assert parse_srt(SRT) == ['Listen to me, please.', 'Year 1984.']


def test_numeric_only_cue_is_not_mistaken_for_block_number() -> None:
    # Реплика «1984» не теряет блок: следующая реплика всё равно читается
    assert 'Year 1984.' in parse_srt(SRT)


def test_crlf_line_endings() -> None:
    assert parse_srt(SRT.replace('\n', '\r\n')) == ['Listen to me, please.', 'Year 1984.']


def test_utf8_bom_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / 'bom.srt'
    path.write_bytes('﻿1\n00:00:01,000 --> 00:00:02,000\nHello\n'.encode())
    assert read_subtitle_lines(path) == ['Hello']


def test_non_utf8_file_falls_back_to_cp1252(tmp_path: Path) -> None:
    path = tmp_path / 'cp1252.srt'
    path.write_bytes('1\n00:00:01,000 --> 00:00:02,000\nCafé\n'.encode('cp1252'))
    assert read_subtitle_lines(path) == ['Café']
