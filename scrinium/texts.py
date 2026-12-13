"""Text helpers for the window and the tool packages.

The tables live in scrinium/language/<code>.py and are read by i18n; this
module only keeps the names the window and older packages call.
"""

from __future__ import annotations

from . import i18n


def set_language(language: str) -> str:
    i18n.set_lang(language)
    return i18n.get_lang()


def language() -> str:
    return i18n.get_lang()


def languages() -> tuple:
    return tuple(i18n.LANGUAGES)


def say(key: str, **fmt) -> str:
    return i18n.t(key, **fmt)


def all_keys() -> list:
    return sorted(i18n.table(i18n.get_lang()))
