"""Language files: identical in every language, and actually used.

The contract is simple: a new language is a new file in
`scrinium/language/`, nothing else is touched. That only protects you if
all language files carry the same keys - which is what this test checks.
"""

from __future__ import annotations

import os

import pytest

from scrinium import texts


@pytest.fixture(autouse=True)
def reset():
    texts.set_language("de")
    yield
    texts.set_language("de")


def test_de_and_en_present():
    assert set(texts.languages()) == {"de", "en"}


def test_languages_share_keys():
    texts.set_language("de")
    de = set(texts.all_keys())
    texts.set_language("en")
    en = set(texts.all_keys())
    assert de == en, (
        f"nur in de: {sorted(de - en)}\n"
        f"nur in en: {sorted(en - de)}"
    )


@pytest.mark.parametrize("key", [
    "fenster.titel",
    "fenster.werkzeuge",
    "fenster.keine_werkzeuge",
    "fenster.werkzeug_starten",
    "werkzeug.bereit",
    "werkzeug.ein",
    "werkzeug.aus",
    "downloadsorter.name",
    "downloadsorter.fertig",
    "downloadsorter.uebersprungen",
    "downloadsorter.rueckgaengig",
    "fehler.allgemein",
])
def test_important_key_in_both(key):
    texts.set_language("de")
    de = texts.say(key)
    texts.set_language("en")
    en = texts.say(key)
    assert de != key, f"{key} fehlt auf Deutsch"
    assert en != key, f"{key} fehlt auf Englisch"


def test_placeholders_replaced():
    texts.set_language("de")
    assert "3" in texts.say("downloadsorter.fertig", anzahl=3)
    texts.set_language("en")
    assert "3" in texts.say("downloadsorter.fertig", anzahl=3)


def test_language_switches_text():
    texts.set_language("de")
    de = texts.say("fenster.werkzeuge")
    texts.set_language("en")
    en = texts.say("fenster.werkzeuge")
    assert de != en


def test_unknown_language_noop():
    texts.set_language("de")
    before = texts.say("fenster.werkzeuge")
    assert texts.set_language("xyz") == "de"
    assert texts.say("fenster.werkzeuge") == before


def test_missing_key_is_visible():
    """No silent fallback text - the key must stay visible."""
    assert texts.say("gibt.es.nicht") == "gibt.es.nicht"


def test_placeholder_without_arg_safe():
    assert isinstance(texts.say("downloadsorter.fertig"), str)


def test_broken_placeholder_safe():
    texts.set_language("de")
    # wrong placeholder -> the text still comes back
    out = texts.say("downloadsorter.fertig", unknown=1)
    assert isinstance(out, str) and out


def test_only_existing_languages():
    assert texts.language() in texts.languages()