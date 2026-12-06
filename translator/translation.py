"""Перевод: DeepL API Free, при исчерпании лимита — офлайн Argos Translate. С общим кэшем."""
import json
import logging
import os
from collections.abc import Callable
from pathlib import Path

import deepl
from dotenv import load_dotenv

BATCH_SIZE = 50  # максимум текстов в одном запросе к DeepL


class DeepLBackend:
    id = 'deepl'
    name = 'DeepL'

    def __init__(self, auth_key: str, source: str, target: str) -> None:
        self._client = deepl.DeepLClient(auth_key)
        self._source = source.upper()
        self._target = target.upper()

    def limit_reached(self) -> bool:
        usage = self._client.get_usage().character
        if usage is None:
            return False
        logging.info(f'DeepL: использовано {usage.count} из {usage.limit} символов')
        return usage.limit_reached

    def translate(self, texts: list[str]) -> list[str]:
        # у параметра extra_body_parameters в библиотеке deepl тип dict без уточнения — Pylance считает это ошибкой
        results = self._client.translate_text(  # pyright: ignore[reportUnknownMemberType]
            texts, source_lang=self._source, target_lang=self._target
        )
        if not isinstance(results, list):
            results = [results]
        return [r.text for r in results]


class ArgosBackend:
    id = 'argos'
    name = 'Argos Translate'

    def __init__(self, source: str, target: str) -> None:
        # Импорт тяжёлый (torch), поэтому только когда Argos действительно нужен
        import argostranslate.package as argos_package  # pyright: ignore[reportMissingTypeStubs]
        import argostranslate.translate as argos_translate  # pyright: ignore[reportMissingTypeStubs]

        # Argos и stanza пишут отладку на каждую строку — оставляем только предупреждения
        logging.getLogger('argostranslate.utils').setLevel(logging.WARNING)
        # stanza сама сбрасывает уровень своего логгера, поэтому фильтр, а не setLevel
        logging.getLogger('stanza').addFilter(lambda record: record.levelno >= logging.ERROR)

        installed = argos_package.get_installed_packages()
        if not any(p.from_code == source and p.to_code == target for p in installed):
            logging.info(f'Argos: скачиваю языковую модель {source}→{target} (один раз, ~100 МБ)')
            argos_package.update_package_index()
            available = argos_package.get_available_packages()
            package = next((p for p in available if p.from_code == source and p.to_code == target), None)
            if package is None:
                raise RuntimeError(f'Argos Translate не поддерживает перевод {source}→{target}')
            argos_package.install_from_path(package.download())

        self._translate: Callable[[str, str, str], str] = argos_translate.translate
        self._source = source
        self._target = target

    def translate(self, texts: list[str]) -> list[str]:
        return [self._translate(text, self._source, self._target) for text in texts]


Backend = DeepLBackend | ArgosBackend


class TranslationCache:
    """Переводы, общие для всех фильмов: {"en-ru": {"текст": ["перевод", "deepl"]}}.

    Без пути кэш живёт только в памяти.
    """

    def __init__(self, path: Path | None, source: str, target: str) -> None:
        self._path = path
        self._data: dict[str, dict[str, list[str]]] = {}
        if path is not None and path.exists():
            self._data = json.loads(path.read_text(encoding='utf-8'))
        self._entries = self._data.setdefault(f'{source}-{target}', {})

    def get(self, text: str) -> tuple[str, str] | None:
        """(перевод, id переводчика) или None."""
        entry = self._entries.get(text)
        return (entry[0], entry[1]) if entry else None

    def put(self, text: str, translation: str, backend_id: str) -> None:
        self._entries[text] = [translation, backend_id]

    def save(self) -> None:
        if self._path is None:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_name(self._path.name + '.tmp')
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding='utf-8')
        tmp.replace(self._path)  # атомарно: прерванный запуск не испортит кэш


class Translator:
    """Переводит через DeepL; без ключа или при исчерпании лимита — через Argos.

    Уже переведённое берётся из кэша и не тратит лимит DeepL. Переводы Argos
    из кэша переводятся через DeepL заново только с retranslate_with_deepl=True:
    лимит DeepL может быть пожизненным, тратить его без спроса нельзя.
    """

    def __init__(
        self,
        source: str = 'en',
        target: str = 'ru',
        cache_path: Path | None = None,
        retranslate_with_deepl: bool = False,
    ) -> None:
        self._source = source
        self._target = target
        load_dotenv()
        self._deepl_key = os.environ.get('DEEPL_AUTH_KEY') or None
        self._cache = TranslationCache(cache_path, source, target)
        self._backend: Backend | None = None  # создаётся при первой необходимости
        self._retranslate_with_deepl = retranslate_with_deepl
        if retranslate_with_deepl and not self._deepl_key:
            logging.warning('--retranslate-with-deepl без DEEPL_AUTH_KEY ничего не изменит')

    def translate_all(self, texts: list[str]) -> list[str]:
        unique = list(dict.fromkeys(texts))  # повторы переводим один раз
        todo = [text for text in unique if self._needs_translation(text)]
        if len(todo) < len(unique):
            logging.info(f'Из кэша: {len(unique) - len(todo)}, нужно перевести: {len(todo)}')
        if todo:
            self._get_backend()  # заранее: если DeepL недоступен, фильтр ниже не тронет переводы Argos

        for start in range(0, len(todo), BATCH_SIZE):
            # Переводчик мог смениться на Argos — тогда переводы Argos из кэша уже не трогаем
            chunk = [text for text in todo[start:start + BATCH_SIZE] if self._needs_translation(text)]
            if chunk:
                backend, translations = self._translate_chunk(chunk)
                for text, translation in zip(chunk, translations):
                    self._cache.put(text, translation, backend.id)
                self._cache.save()  # после каждого пакета: прерванный запуск не теряет работу
                logging.info(f'{backend.name}: переведено {min(start + BATCH_SIZE, len(todo))}/{len(todo)}')

        result: list[str] = []
        for text in texts:
            entry = self._cache.get(text)
            assert entry is not None
            result.append(entry[0])
        return result

    def _needs_translation(self, text: str) -> bool:
        entry = self._cache.get(text)
        if entry is None:
            return True
        return entry[1] == ArgosBackend.id and self._retranslate_with_deepl and self._deepl_available()

    def _deepl_available(self) -> bool:
        if self._backend is None:
            return self._deepl_key is not None
        return isinstance(self._backend, DeepLBackend)

    def _get_backend(self) -> Backend:
        if self._backend is None:
            self._backend = self._create_backend()
        return self._backend

    def _create_backend(self) -> Backend:
        if not self._deepl_key:
            logging.warning('DEEPL_AUTH_KEY не задан (см. README) — перевожу офлайн через Argos Translate')
            return ArgosBackend(self._source, self._target)
        deepl_backend = DeepLBackend(self._deepl_key, self._source, self._target)
        if deepl_backend.limit_reached():
            logging.warning('Лимит DeepL исчерпан — перевожу через Argos Translate')
            return ArgosBackend(self._source, self._target)
        return deepl_backend

    def _translate_chunk(self, chunk: list[str]) -> tuple[Backend, list[str]]:
        backend = self._get_backend()
        if isinstance(backend, DeepLBackend):
            try:
                return backend, backend.translate(chunk)
            except deepl.QuotaExceededException:
                logging.warning('Лимит DeepL исчерпан — переключаюсь на Argos Translate')
                backend = self._backend = ArgosBackend(self._source, self._target)
        return backend, backend.translate(chunk)
