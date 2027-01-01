"""Language tables and the small translator on top of them.

The texts live in scrinium/language/<code>.py; each file holds one plain
TEXTS dict. An installed .tool package may ship the same pair under
language/ - those keys are merged in, prefixed with the tool id, so every
tool carries its own translation and the host stays free of tool text.
"""

from __future__ import annotations

import importlib.util
import logging
import os

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "language")
LANGUAGES = ("de", "en")
FALLBACK = "en"

LOG = logging.getLogger(__name__)


def _read(path: str, module_name: str) -> dict[str, str]:
    try:
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            return {}
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        table = getattr(module, "TEXTS", None)
        return dict(table) if isinstance(table, dict) else {}
    except Exception:
        LOG.exception("language table %s not loaded", path)
        return {}


def _load(code: str) -> dict[str, str]:
    return _read(os.path.join(FOLDER, f"{code}.py"), f"_scrinium_texts_{code}")


BASE: dict[str, dict[str, str]] = {}
for _code in LANGUAGES:
    BASE[_code] = _load(_code)

STRINGS: dict[str, dict[str, str]] = {code: dict(BASE[code]) for code in LANGUAGES}


def reset_tools() -> None:
    """Drops every tool table, back to the host texts."""
    for code in LANGUAGES:
        STRINGS[code] = dict(BASE[code])


def add_tool(folder: str, ident: str) -> int:
    """Merges the language/ pair of an installed tool. Returns keys added.

    Only keys under ``<ident>.`` are taken; a package must never overwrite
    a host text such as ``settings.trust``.
    """
    prefix = f"{ident}."
    added = 0
    for code in LANGUAGES:
        path = os.path.join(folder, "language", f"{code}.py")
        if not os.path.isfile(path):
            continue
        extra = _read(path, f"_scrinium_tool_texts_{ident}_{code}")
        for text_key, text in extra.items():
            if isinstance(text_key, str) and isinstance(text, str) \
                    and text_key.startswith(prefix):
                STRINGS[code][text_key] = text
                added += 1
    return added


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
