import json
from pathlib import Path

import pytest

from translator import extract
from translator.extract import SubtitleStream, extract_subtitles, language_matches, parse_ffprobe_output

SRT_EN = '1\n00:00:01,000 --> 00:00:02,000\nListen to me, please.\n'
SRT_RU = '1\n00:00:01,000 --> 00:00:02,000\nВыслушайте меня, пожалуйста.\n'


def ffprobe_json(*streams: dict[str, object]) -> str:
    return json.dumps({'streams': list(streams)})


def stream(number: int, codec: str = 'subrip', language: str | None = None, title: str | None = None) -> SubtitleStream:
    return SubtitleStream(number=number, index=number + 2, codec=codec, language=language, title=title)


def test_parse_ffprobe_output() -> None:
    output = ffprobe_json(
        {'index': 3, 'codec_name': 'subrip', 'tags': {'language': 'rus'}},
        {'index': 4, 'codec_name': 'hdmv_pgs_subtitle', 'tags': {'language': 'eng', 'title': 'Full'}},
        {'index': 5, 'codec_name': 'ass'},
    )
    assert parse_ffprobe_output(output) == [
        SubtitleStream(0, 3, 'subrip', 'rus', None),
        SubtitleStream(1, 4, 'hdmv_pgs_subtitle', 'eng', 'Full'),
        SubtitleStream(2, 5, 'ass', None, None),
    ]


@pytest.mark.parametrize(('tag', 'expected'), [('eng', True), ('en', True), ('ENG', True), ('rus', False), ('und', False), (None, False)])
def test_language_matches(tag: str | None, expected: bool) -> None:
    assert language_matches(tag, 'en') is expected


class FakeVideo:
    """Подменяет ffprobe/ffmpeg: дорожки и их содержимое заданы в тесте."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, streams: list[SubtitleStream], contents: dict[int, str]) -> None:
        self.extracted: list[int] = []
        monkeypatch.setattr(extract, 'probe_subtitle_streams', lambda video: streams)

        def fake_extract(video: Path, s: SubtitleStream, output: Path) -> None:
            if not s.is_text:
                raise RuntimeError('bitmap')
            self.extracted.append(s.number)
            output.write_text(contents[s.number], encoding='utf-8')

        monkeypatch.setattr(extract, 'extract_stream', fake_extract)


def test_picks_tagged_english_track(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    FakeVideo(monkeypatch, [stream(0, language='rus'), stream(1, language='eng')], {0: SRT_RU, 1: SRT_EN})
    assert extract_subtitles(Path('movie.mkv'), tmp_path / 'out.srt').number == 1


def test_prefers_full_track_over_forced(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    streams = [stream(0, language='eng', title='Forced'), stream(1, language='eng', title='Full')]
    FakeVideo(monkeypatch, streams, {0: SRT_EN, 1: SRT_EN})
    assert extract_subtitles(Path('movie.mkv'), tmp_path / 'out.srt').number == 1


def test_untagged_tracks_detected_by_content(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    FakeVideo(monkeypatch, [stream(0), stream(1)], {0: SRT_RU, 1: SRT_EN})
    output = tmp_path / 'out.srt'
    assert extract_subtitles(Path('movie.mkv'), output).number == 1
    assert output.read_text(encoding='utf-8') == SRT_EN


def test_bitmap_only_tracks_raise(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    FakeVideo(monkeypatch, [stream(0, codec='hdmv_pgs_subtitle', language='eng')], {})
    with pytest.raises(RuntimeError, match='--track'):
        extract_subtitles(Path('movie.mkv'), tmp_path / 'out.srt')


def test_explicit_track(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = FakeVideo(monkeypatch, [stream(0, language='rus'), stream(1, language='eng')], {0: SRT_RU, 1: SRT_EN})
    assert extract_subtitles(Path('movie.mkv'), tmp_path / 'out.srt', track=0).number == 0
    assert fake.extracted == [0]


def test_explicit_track_out_of_range(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    FakeVideo(monkeypatch, [stream(0)], {0: SRT_EN})
    with pytest.raises(RuntimeError, match='#5'):
        extract_subtitles(Path('movie.mkv'), tmp_path / 'out.srt', track=5)


def test_missing_ffmpeg_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('PATH', '')
    with pytest.raises(RuntimeError, match='установите ffmpeg'):
        extract.probe_subtitle_streams(Path('movie.mkv'))
