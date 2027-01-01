"""Guards for the language tables: every catalogue must carry the same keys."""

from __future__ import annotations

import importlib.util
import os
import re

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
LANG_DIR = os.path.join(HERE, "..", "scrinium", "language")
CODES = ("en", "de")
UMLAUTS = re.compile(r"[äöüÄÖÜß]")


def table(code: str) -> dict[str, str]:
    spec = importlib.util.spec_from_file_location(f"table_{code}", os.path.join(LANG_DIR, f"{code}.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TEXTS


@pytest.fixture(scope="module")
def tables() -> dict[str, dict[str, str]]:
    return {code: table(code) for code in CODES}


def test_every_language_ships_a_table(tables):
    for code in CODES:
        assert tables[code], f"{code}.py is empty or missing"


def test_keys_match_across_languages(tables):
    en, de = set(tables["en"]), set(tables["de"])
    assert not en - de, f"missing in de.py: {sorted(en - de)}"
    assert not de - en, f"missing in en.py: {sorted(de - en)}"


def test_no_empty_texts(tables):
    empty = [f"{code}:{key}" for code, table_ in tables.items() for key, value in table_.items() if not value.strip()]
    assert not empty, f"empty texts: {empty}"


def test_keys_are_lowercase_namespaces(tables):
    bad = [key for key in tables["en"] if key != key.lower() or " " in key]
    assert not bad, f"keys must be lowercase without spaces: {bad}"


def test_english_carries_no_umlauts(tables):
    offenders = [key for key in tables["en"] if UMLAUTS.search(key)]
    assert not offenders, f"umlauts belong in de.py only: {offenders}"


def test_german_differs_from_english(tables):
    identical = [key for key in tables["en"] if tables["de"].get(key) == tables["en"][key]]
    ratio = len(identical) / max(len(tables["en"]), 1)
    assert ratio < 0.5, f"{len(identical)} german texts are copies of the english ones"


def _emoji(value: str) -> bool:
    return any(ord(ch) >= 0x1F000 or 0x2600 <= ord(ch) <= 0x27BF for ch in value)


def test_no_display_text_carries_emoji(tables):
    offenders = [f"{code}:{key}" for code, table_ in tables.items()
                 for key, value in table_.items() if _emoji(value)]
    assert not offenders, f"emoji icons belong in svg, not in text: {offenders}"


def test_reviewed_wording_is_plain(tables):
    """Section 5 of issue #67: understandable names instead of jargon."""
    en = tables["en"]
    assert en["window.offline_badge"] == "Runtime: Local Sandbox"
    assert "Activity log" in en["window.status_logs"]
    assert en["window.tool_details"] == "Package info and safety"
    assert "Local sandbox" in en["tool.sandbox_local"]
    assert "checksum" in en["tool.checksum"].lower()
    assert "&" not in en["window.tool_details"]
    assert "-" not in en["window.tool_details"]
    assert tables["de"]["window.offline_badge"] == "Laufzeit: Lokale Sandbox"


def test_a_tool_merges_its_own_tables(tmp_path):
    """A .tool package carries language/<code>.py; the host merges them."""
    from scrinium import i18n

    pkg = tmp_path / "demo"
    lang = pkg / "language"
    lang.mkdir(parents=True)
    (lang / "en.py").write_text('TEXTS = {"demo.name": "Demo", "demo.done": "Done"}\n',
                                encoding="utf-8")
    (lang / "de.py").write_text('TEXTS = {"demo.name": "Demo", "demo.done": "Fertig"}\n',
                                encoding="utf-8")

    added = i18n.add_tool(str(pkg), "demo")
    assert added == 4
    i18n.set_lang("de")
    assert i18n.t("demo.done") == "Fertig"
    i18n.set_lang("en")
    assert i18n.t("demo.done") == "Done"
    i18n.reset_tools()
    assert i18n.t("demo.done") == "demo.done"


def test_a_tool_without_tables_adds_nothing(tmp_path):
    from scrinium import i18n

    assert i18n.add_tool(str(tmp_path), "empty") == 0
