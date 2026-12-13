
from __future__ import annotations

import importlib.util
import os

LANGUAGES = ("de", "en")
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "language")

_lang = "de"
_texts: dict = {}


def _load_texts(language: str) -> dict:
    global _texts
    path = os.path.join(FOLDER, f"{language}.py")
    if not os.path.isfile(path):
        return _texts
    try:
        spec = importlib.util.spec_from_file_location(f"_scrinium_{language}", path)
        if spec is None or spec.loader is None:
            return _texts
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        table = getattr(module, "TEXTS", None)
        if isinstance(table, dict):
            _texts = table
    except Exception:
        pass
    return _texts


def set_language(language: str) -> str:
    global _lang
    if language in LANGUAGES:
        _lang = language
        _load_texts(language)
    return _lang


def language() -> str:
    return _lang


def languages() -> tuple:
    found = []
    try:
        for name in sorted(os.listdir(FOLDER)):
            if name.endswith(".py") and not name.startswith("_"):
                found.append(name[:-3])
    except OSError:
        pass
    return tuple(found) or LANGUAGES


def say(key: str, **fmt) -> str:
    if not _texts:
        _load_texts(_lang)

    text = _texts.get(key)
    if text is None:
        for code in LANGUAGES:
            _load_texts(code)
            if key in _texts:
                text = _texts[key]
                break
    if text is None:
        return key

    if fmt:
        try:
            return text.format(**fmt)
        except (KeyError, IndexError, ValueError):
            return text
    return text


# 1.0.0 packages call the former name
sag = say


def all_keys() -> list:
    return sorted(_texts)