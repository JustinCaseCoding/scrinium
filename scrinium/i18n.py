"""Language tables and the small translator on top of them.

The texts live in scrinium/language/<code>.py; each file holds one plain
TEXTS dict. Nothing else in the package hardcodes a user visible sentence.
"""

from __future__ import annotations

import importlib.util
import os

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "language")
LANGUAGES = ("de", "en")
FALLBACK = "en"


def _load(code: str) -> dict[str, str]:
    path = os.path.join(FOLDER, f"{code}.py")
    try:
        spec = importlib.util.spec_from_file_location(f"_scrinium_texts_{code}", path)
        if spec is None or spec.loader is None:
            return {}
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        table = getattr(module, "TEXTS", None)
        return dict(table) if isinstance(table, dict) else {}
    except Exception:
        return {}


STRINGS: dict[str, dict[str, str]] = {}
for _code in LANGUAGES:
    STRINGS[_code] = _load(_code)


def table(code: str) -> dict[str, str]:
    return STRINGS.get(code) or STRINGS.get(FALLBACK) or {}


class T:

    def __init__(self, lang: str = FALLBACK):
        self.lang = lang if lang in STRINGS else FALLBACK

    def __call__(self, text_key: str, **kw) -> str:
        text = table(self.lang).get(text_key)
        if text is None:
            text = (table(FALLBACK).get(text_key)
                    or table("de").get(text_key) or text_key)
        if kw:
            try:
                return text.format(**kw)
            except (KeyError, IndexError, ValueError):
                return text
        return text

    def set(self, lang: str) -> None:
        if lang in STRINGS:
            self.lang = lang

    def num(self, value: int) -> str:
        return f"{int(value):,}".replace(",", table(self.lang).get("thousands_sep", ","))


_TR = T(FALLBACK)


def t(text_key: str, **kw) -> str:
    return _TR(text_key, **kw)


def set_lang(lang: str) -> None:
    _TR.set(lang)


def get_lang() -> str:
    return _TR.lang
