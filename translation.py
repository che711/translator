"""Перевод текстов: DeepL API Free, а когда лимит исчерпан — офлайн Argos Translate."""
import os
import logging
from collections.abc import Callable

import deepl
from dotenv import load_dotenv

BATCH_SIZE = 50  # максимум текстов в одном запросе к DeepL


class DeepLBackend:
    name = 'DeepL'

    def __init__(self, auth_key: str, source: str, target: str) -> None:
        self._client = deepl.DeepLClient(auth_key)
        self._source = source.upper()
        self._target = target.upper()

    def limit_reached(self) -> bool:
        usage = self._client.get_usage().character
        if usage is None:
            return False
        logging.info(f'DeepL: использовано {usage.count} из {usage.limit} символов в этом месяце')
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


class Translator:
    """Переводит через DeepL; при исчерпании лимита (или без ключа) переходит на Argos."""

    def __init__(self, source: str = 'en', target: str = 'ru') -> None:
        self._source = source
        self._target = target
        self._backend: DeepLBackend | ArgosBackend

        load_dotenv()
        auth_key = os.environ.get('DEEPL_AUTH_KEY')
        if not auth_key:
            logging.warning('DEEPL_AUTH_KEY не задан (см. README) — перевожу офлайн через Argos Translate')
            self._backend = ArgosBackend(source, target)
            return

        deepl_backend = DeepLBackend(auth_key, source, target)
        if deepl_backend.limit_reached():
            logging.warning('Лимит DeepL на этот месяц исчерпан — перевожу через Argos Translate')
            self._backend = ArgosBackend(source, target)
        else:
            self._backend = deepl_backend

    def translate_all(self, texts: list[str]) -> list[str]:
        unique = list(dict.fromkeys(texts))  # повторы переводим один раз
        cache: dict[str, str] = {}

        for start in range(0, len(unique), BATCH_SIZE):
            chunk = unique[start:start + BATCH_SIZE]
            cache.update(zip(chunk, self._translate_chunk(chunk)))
            logging.info(f'{self._backend.name}: переведено {min(start + BATCH_SIZE, len(unique))}/{len(unique)}')

        return [cache[text] for text in texts]

    def _translate_chunk(self, chunk: list[str]) -> list[str]:
        if isinstance(self._backend, DeepLBackend):
            try:
                return self._backend.translate(chunk)
            except deepl.QuotaExceededException:
                logging.warning('Лимит DeepL исчерпан — переключаюсь на Argos Translate')
                self._backend = ArgosBackend(self._source, self._target)
        return self._backend.translate(chunk)


def translate_all(texts: list[str], source: str = 'en', target: str = 'ru') -> list[str]:
    return Translator(source, target).translate_all(texts)
