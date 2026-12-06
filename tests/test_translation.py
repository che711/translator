import json
from pathlib import Path

import deepl
import pytest

from translator import translation
from translator.translation import Translator


class FakeDeepL:
    id = 'deepl'
    name = 'DeepL'
    calls: list[list[str]] = []
    quota_after_calls: int | None = None  # после стольких вызовов — QuotaExceededException
    limit_reached_at_start = False

    def __init__(self, auth_key: str, source: str, target: str) -> None:
        pass

    def limit_reached(self) -> bool:
        return FakeDeepL.limit_reached_at_start

    def translate(self, texts: list[str]) -> list[str]:
        if FakeDeepL.quota_after_calls is not None and len(FakeDeepL.calls) >= FakeDeepL.quota_after_calls:
            raise deepl.QuotaExceededException('quota')
        FakeDeepL.calls.append(texts)
        return [f'DL:{t}' for t in texts]


class FakeArgos:
    id = 'argos'
    name = 'Argos Translate'
    calls: list[list[str]] = []

    def __init__(self, source: str, target: str) -> None:
        pass

    def translate(self, texts: list[str]) -> list[str]:
        FakeArgos.calls.append(texts)
        return [f'AR:{t}' for t in texts]


@pytest.fixture(autouse=True)
def fake_backends(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeDeepL.calls, FakeArgos.calls = [], []
    FakeDeepL.quota_after_calls, FakeDeepL.limit_reached_at_start = None, False
    monkeypatch.setattr(translation, 'DeepLBackend', FakeDeepL)
    monkeypatch.setattr(translation, 'ArgosBackend', FakeArgos)
    monkeypatch.setattr(translation, 'BATCH_SIZE', 2)
    monkeypatch.setattr(translation, 'load_dotenv', lambda: None)
    monkeypatch.setenv('DEEPL_AUTH_KEY', 'fake:fx')


def test_deepl_used_and_duplicates_translated_once() -> None:
    assert Translator().translate_all(['a', 'b', 'a']) == ['DL:a', 'DL:b', 'DL:a']
    assert FakeDeepL.calls == [['a', 'b']]


def test_no_key_uses_argos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('DEEPL_AUTH_KEY')
    assert Translator().translate_all(['a']) == ['AR:a']
    assert FakeDeepL.calls == []


def test_quota_exceeded_mid_run_switches_to_argos() -> None:
    FakeDeepL.quota_after_calls = 1
    assert Translator().translate_all(['a', 'b', 'c', 'd']) == ['DL:a', 'DL:b', 'AR:c', 'AR:d']


def test_limit_reached_at_start_uses_argos() -> None:
    FakeDeepL.limit_reached_at_start = True
    assert Translator().translate_all(['a']) == ['AR:a']
    assert FakeDeepL.calls == []


def test_cache_is_saved_and_reused(tmp_path: Path) -> None:
    cache = tmp_path / 'cache.json'
    Translator(cache_path=cache).translate_all(['a', 'b'])
    assert json.loads(cache.read_text(encoding='utf-8')) == {'en-ru': {'a': ['DL:a', 'deepl'], 'b': ['DL:b', 'deepl']}}

    FakeDeepL.calls = []
    assert Translator(cache_path=cache).translate_all(['b', 'c']) == ['DL:b', 'DL:c']
    assert FakeDeepL.calls == [['c']]  # «b» взят из кэша


def test_cache_separates_language_pairs(tmp_path: Path) -> None:
    cache = tmp_path / 'cache.json'
    Translator('en', 'ru', cache).translate_all(['a'])
    Translator('en', 'de', cache).translate_all(['a'])
    assert len(FakeDeepL.calls) == 2


def test_argos_translations_kept_by_default(tmp_path: Path) -> None:
    cache = tmp_path / 'cache.json'
    cache.write_text(json.dumps({'en-ru': {'a': ['AR:a', 'argos']}}), encoding='utf-8')
    assert Translator(cache_path=cache).translate_all(['a', 'b']) == ['AR:a', 'DL:b']
    assert FakeDeepL.calls == [['b']]  # лимит DeepL на «a» не потрачен


def test_retranslate_with_deepl_replaces_argos_translations(tmp_path: Path) -> None:
    cache = tmp_path / 'cache.json'
    cache.write_text(json.dumps({'en-ru': {'a': ['AR:a', 'argos'], 'b': ['DL:b', 'deepl']}}), encoding='utf-8')
    assert Translator(cache_path=cache, retranslate_with_deepl=True).translate_all(['a', 'b']) == ['DL:a', 'DL:b']
    assert FakeDeepL.calls == [['a']]  # переводы DeepL не переделываются
    assert json.loads(cache.read_text(encoding='utf-8'))['en-ru']['a'] == ['DL:a', 'deepl']


def test_argos_cache_not_redone_when_deepl_unavailable(tmp_path: Path) -> None:
    cache = tmp_path / 'cache.json'
    cache.write_text(json.dumps({'en-ru': {'a': ['AR:a', 'argos']}}), encoding='utf-8')
    FakeDeepL.limit_reached_at_start = True
    assert Translator(cache_path=cache, retranslate_with_deepl=True).translate_all(['a', 'b']) == ['AR:a', 'AR:b']
    assert FakeArgos.calls == [['b']]


def test_nothing_to_translate_does_not_create_backend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise AssertionError('переводчик не должен создаваться')

    monkeypatch.setattr(translation, 'DeepLBackend', fail)
    assert Translator().translate_all([]) == []
