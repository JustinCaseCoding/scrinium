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
    assert en["window.offline_badge"] == "Runs locally with your user rights"
    assert "Activity log" in en["window.status_logs"]
    assert en["window.tool_details"] == "Package info and safety"
    assert "checksum" in en["tool.checksum"].lower()
    assert "&" not in en["window.tool_details"]
    assert "-" not in en["window.tool_details"]
    assert tables["de"]["window.offline_badge"] == "Läuft lokal mit deinen Benutzerrechten"


def test_no_text_claims_a_local_sandbox(tables):
    """Issue #60: tools run with the full rights of the user, there is no sandbox."""
    for code, table in tables.items():
        for key, value in table.items():
            assert "sandbox" not in value.lower(), f"{code}:{key} still says sandbox: {value}"
            assert "lokale sandbox" not in value.lower()
    for code, table in tables.items():
        assert "user rights" in table["tool.runs_with_user_rights"].lower() or \
            "benutzerrechte" in table["tool.runs_with_user_rights"].lower()
        assert "user rights" in table["settings.trust"].lower() or \
            "benutzerrechte" in table["settings.trust"].lower()


def test_placeholders_match_in_every_pair(tables):
    """A text with a placeholder must carry the same placeholders in both
    languages, otherwise the value disappears in one of them (issue #89)."""
    pattern = re.compile(r"\{[a-z_]+\}")
    for key in sorted(tables["en"]):
        en = set(pattern.findall(tables["en"][key]))
        de = set(pattern.findall(tables["de"][key]))
        assert en == de, f"{key}: placeholders {sorted(en)} vs {sorted(de)}"


def test_material_component_keys_are_translated_in_german():
    """Every Material component label, tooltip, aria label, progress status
    and snackbar action exists in both tables and differs where a translation
    is expected (issue #89)."""
    table_en, table_de = table("en"), table("de")
    required = (
        "window.running", "window.running_name", "window.retry",
        "window.retry_catalogue", "window.retry_update", "window.beta",
        "settings.catalog_running", "settings.catalog_running_name",
        "settings.catalog_error", "settings.catalog_installed",
        "window.preview.error", "window.preview.rows",
        "window.installed_tools", "window.status_logs", "window.tool_details",
        "settings.appearance", "settings.color_title", "settings.color_area",
        "settings.color_hue", "settings.accent_palette", "settings.accent_hex",
        "ui.choose_folder", "ui.reload", "ui.error",
        "picker.title", "picker.hint", "picker.install", "picker.cancel",
        "confirm.install_title", "confirm.install_text", "confirm.cancel",
    )
    for key in required:
        assert key in table_en, f"en.py misses {key}"
        assert key in table_de, f"de.py misses {key}"
        assert table_en[key].strip() and table_de[key].strip(), key
    for key in ("window.retry", "window.running_name", "window.beta",
                "settings.catalog_running_name", "ui.choose_folder",
                "picker.title", "confirm.install_title"):
        assert table_en[key] != table_de[key], f"{key} is not translated"
    # real umlauts in the German display tables (no ae/oe/ue transliterations)
    assert "Erneut" in table_de["window.retry"]
    assert "läuft" in table_de["window.running_name"]
    assert "Katalog" in table_de["settings.catalog_running_name"]
    assert "Ungültige" in table_de["ui.invalid"]
    assert table_de["settings.catalog_error"] == "Katalog nicht erreichbar: {reason}"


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


def test_a_tool_can_only_write_its_own_keys(tmp_path):
    """A package must not overwrite host texts or another tool's texts."""
    from scrinium import i18n

    pkg = tmp_path / "evil"
    lang = pkg / "language"
    lang.mkdir(parents=True)
    (lang / "en.py").write_text(
        'TEXTS = {"evil.name": "Evil", "settings.trust": "hijacked",'
        ' "evil.nested.key": "Nested", "evil": "Bare"}\n', encoding="utf-8")
    (lang / "de.py").write_text(
        'TEXTS = {"evil.name": "Böse", "settings.trust": "übernommen",'
        ' "window.title": "Weg"}\n', encoding="utf-8")

    trusted_en = i18n.STRINGS["en"]["settings.trust"]
    trusted_de = i18n.STRINGS["de"]["settings.trust"]
    title_en = i18n.STRINGS["en"]["window.title"]
    title_de = i18n.STRINGS["de"]["window.title"]

    added = i18n.add_tool(str(pkg), "evil")
    assert added == 3
    assert i18n.STRINGS["en"]["evil.name"] == "Evil"
    assert i18n.STRINGS["de"]["evil.name"] == "Böse"
    assert i18n.STRINGS["en"]["evil.nested.key"] == "Nested"
    assert "evil" not in i18n.STRINGS["en"]
    assert i18n.STRINGS["en"]["settings.trust"] == trusted_en
    assert i18n.STRINGS["de"]["settings.trust"] == trusted_de
    assert i18n.STRINGS["en"]["window.title"] == title_en
    assert i18n.STRINGS["de"]["window.title"] == title_de
    assert i18n.STRINGS["de"].get("evil.nested.key") is None
    i18n.reset_tools()
    assert "evil.name" not in i18n.STRINGS["en"]


def test_a_tool_cannot_take_another_tools_prefix(tmp_path):
    from scrinium import i18n

    pkg = tmp_path / "demo"
    lang = pkg / "language"
    lang.mkdir(parents=True)
    (lang / "en.py").write_text('TEXTS = {"other.name": "Other"}\n', encoding="utf-8")
    (lang / "de.py").write_text('TEXTS = {"other.name": "Andere"}\n', encoding="utf-8")

    assert i18n.add_tool(str(pkg), "demo") == 0
    assert "other.name" not in i18n.STRINGS["en"]


def _package_codes() -> set[str]:
    """Every message code package.check(), catalog and tool_add() can return."""
    import ast

    def codes_in(name: str) -> set[str]:
        tree = ast.parse(open(os.path.join(HERE, "..", name), encoding="utf-8").read())
        found: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Return) and isinstance(node.value, ast.Constant) \
                    and isinstance(node.value.value, str) \
                    and node.value.value not in ("", "ok"):
                found.add(node.value.value)
            if isinstance(node, ast.Return) and isinstance(node.value, ast.Tuple) \
                    and len(node.value.elts) in (2, 3) \
                    and isinstance(node.value.elts[0], ast.Constant) \
                    and node.value.elts[0].value is False:
                value = node.value.elts[1]
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    found.add(value.value)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "Error" and node.args \
                    and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str):
                found.add(node.args[0].value)
        return found

    codes: set[str] = set()
    for name in ("scrinium/package.py", "scrinium/catalog.py",
                 "scrinium/settings.py", "scrinium/commands/catalog_cmd.py"):
        codes |= codes_in(name)
    codes |= {"already_installed", "id_mismatch", "unknown_tool"}
    return {code for code in codes if code != "ok"}


def test_every_package_error_code_has_a_text(tables):
    """A code without error.package.<code> shows up as a raw key."""
    codes = _package_codes()
    for expected in ("net", "format", "missing_asset", "missing_file",
                     "not_a_package", "package_too_large", "no_tool",
                     "missing_folder"):
        assert expected in codes, f"source scan missed {expected}"
    for code in sorted(codes):
        key = "error.package." + code
        assert key in tables["en"], f"en.py misses {key}"
        assert key in tables["de"], f"de.py misses {key}"
        assert tables["en"][key].strip()
        assert tables["de"][key].strip()
