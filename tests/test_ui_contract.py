"""The contract between the ui, python and the exe.

This class of bugs caused "only one of all these buttons works" - and
NO test caught it:

1. ``window.html`` read ``settings.sprache``, python delivers
   ``settings.language``. The language button could never switch,
   because the value was always undefined.
2. ``bridge.choose_folder`` called
   ``create_file_dialog(..., func=zurueck)``. That parameter does not
   exist in pywebview -> TypeError. Since the javascript had no
   .catch(), the error was silent: the button simply did nothing.
3. ``Scrinium.spec`` did not bundle ``settings.html`` and ``tools/``.
   In the exe the file was missing, so ``open_settings()`` silently
   returned "" - and the sidebar showed "not there yet".
4. ``tools_dir()`` used ``base_dir()``, which for a onefile exe
   points to the folder next to the exe instead of ``_MEIPASS``.

The tests here compare keys and files directly against each other,
so the same breakage cannot slip through unnoticed again.
"""

from __future__ import annotations

import inspect
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRINIUM = os.path.join(ROOT, "scrinium")


def lies(*teile: str) -> str:
    return open(os.path.join(ROOT, *teile), encoding="utf-8").read()


def js_teil(datei: str) -> str:
    """Only the <script> block - statements about the behaviour of the page."""
    s = lies("scrinium", datei)
    i = s.rfind("<script>")
    return s[i:] if i >= 0 else ""


# --------------------------------------------------------------------------
# 1. keys: what python returns must be read by the js too
# --------------------------------------------------------------------------
def test_window_reads_the_keys_python_sends():
    """window.html must not invent keys (sprache vs language)."""
    bridge = lies("scrinium", "bridge.py")
    m = re.search(r"ZUSTAND\[.settings.\] = \{(.*?)\}", bridge, re.S)
    assert m, "die settings-Struktur wurde nicht gefunden"
    geliefert = set(re.findall(r"'(\w+)':", m.group(1)))

    gelesen = set(re.findall(r"settings\.(\w+)", js_teil("window.html")))
    fehlend = gelesen - geliefert
    assert not fehlend, (
        f"window.html liest Schluessel, die Python nicht liefert: "
        f"{sorted(fehlend)}   (Python liefert: {sorted(geliefert)})")


def test_window_does_not_read_sprache():
    """The concrete bug, so it does not come back."""
    assert "settings.sprache" not in js_teil("window.html")


def test_settings_window_reads_the_keys_python_sends():
    """The same for settings.html against settings_lesen()."""
    bridge = lies("scrinium", "bridge.py")
    # what settings_lesen() contains according to its return value
    block = bridge[bridge.find("def settings_lesen"):]
    block = block[:block.find("\ndef ")]
    geliefert = set(re.findall(r'"(\w+)":', block))

    gelesen = set(re.findall(r"\b(?:d|dat|state)\.(\w+)",
                             js_teil("settings.html")))
    # only those that really come from the response
    bekannt = {"language", "downloads_folder", "downloads_min_age", "auto_apply",
               "regeln", "ordner", "eigene_werkzeuge",
               "tools_mitgeliefert", "texte"}
    fehlend = (gelesen & bekannt) - geliefert
    assert not fehlend, f"settings.html liest unbekannte Schluessel: {fehlend}"


# --------------------------------------------------------------------------
# 2. api calls: every one must exist in python
# --------------------------------------------------------------------------
def test_every_api_call_exists_in_python():
    win = lies("scrinium", "window.py")
    # the Api class: everything between "class Api" and "return Api()"
    i = win.find("class Api")
    j = win.find("return Api()")
    assert i > 0 and j > i
    methoden = set(re.findall(r"def (\w+)\(", win[i:j]))

    for datei in ("window.html", "settings.html"):
        gerufen = set(re.findall(r"\b(?:API|api)\[?\.?(\w+)\(",
                                 js_teil(datei)))
        gerufen -= {"function", "then", "catch", "console", "sag", "el",
                    "document", "querySelector", "getElementById", "log",
                    "error"}
        fehlend = {g for g in gerufen if g not in methoden}
        assert not fehlend, f"{datei} ruft unbekannte API-Funktionen: {fehlend}"


def test_choose_folder_matches_the_pywebview_signature():
    """create_file_dialog has NO func parameter.

    A func= argument raises TypeError. Without .catch() in javascript
    the button was silent afterwards - hence this test.
    """
    webview = pytest.importorskip("webview")
    signatur = inspect.signature(webview.Window.create_file_dialog)
    assert "func" not in signatur.parameters, (
        "pywebview hat jetzt einen func-Parameter - bridge.py pruefen")

    quelle = lies("scrinium", "bridge.py")
    block = quelle[quelle.find("def choose_folder"):]
    block = block[:block.find("\ndef ")]
    assert "func=" not in block, (
        "choose_folder ruft create_file_dialog mit func= auf - das wirft "
        "TypeError und der Knopf bleibt stumm")


def test_html_reacts_to_rejected_promises():
    """No more silent errors: both sides have a handler."""
    for datei in ("window.html", "settings.html"):
        assert "unhandledrejection" in js_teil(datei), (
            f"{datei} hat keinen unhandledrejection-Handler - ein "
            f"abgelehntes Promise bleibt dort unsichtbar")


# --------------------------------------------------------------------------
# 3. the exe: everything needed must be in the spec
# --------------------------------------------------------------------------
def test_spec_collects_settings_html_and_tools(monkeypatch):
    """The spec must really COLLECT the files, not just name them.

    A plain ``assert "settings.html" in spec`` would also pass with
    ``if False: html_datas.append(...)`` - exactly what a mutation test
    showed. Therefore the spec head is executed here and the resulting
    data directory is checked.
    """
    monkeypatch.setenv("SCRINIUM_SRC", ROOT)
    pytest.importorskip("PyInstaller", reason="Spec-Kopf importiert PyInstaller-Hooks")
    spec = lies("Scrinium.spec")
    kopf = spec[:spec.find("a = Analysis(")]
    assert kopf, "Analysis() nicht in der Spec gefunden"

    ns: dict = {}
    exec(compile(kopf, "Scrinium.spec", "exec"), ns)  # noqa: S102

    daten = (ns["asset_datas"] + ns["html_datas"] + ns["sprache_datas"]
             + ns["tools_datas"] + ns["webview_datas"])
    assert daten, "die Spec sammelt gar nichts ein"

    quellen = {os.path.normcase(str(q)) for q, _ in daten}
    erwartet = os.path.normcase(os.path.join(SCRINIUM, "settings.html"))
    assert erwartet in quellen, (
        "settings.html landet nicht in den Daten - open_settings() gibt "
        "in der EXE still '' zurueck")

    # the datas= line must really contain the tools - otherwise they
    # get collected and then thrown away.
    datas_zeilen = [z.strip() for z in spec.splitlines()
                    if z.strip().startswith("datas=")]
    assert datas_zeilen, "keine datas=-Zeile in der Spec"
    assert any("tools_datas" in z for z in datas_zeilen), (
        f"tools_datas fehlt in der datas=-Zeile: {datas_zeilen}")
    assert any("html_datas" in z for z in datas_zeilen), datas_zeilen

    ziele = [ziel for _, ziel in daten]
    assert any(z.startswith("tools") for z in ziele), (
        f"kein Werkzeugordner in den Daten: {ziele}")


def test_tools_dir_finds_bundled_tools_in_meipass(tmp_path, monkeypatch):
    """Onefile exe: PyInstaller unpacks into _MEIPASS.

    ``base_dir()`` points to the folder NEXT TO the exe for a onefile
    exe and never hit _MEIPASS - so the sidebar stayed empty in the
    finished program ("not there yet").

    What is checked is the behaviour: with _MEIPASS set, the search must
    happen there. A plain string comparison on "_MEIPASS" would also
    pass with ``meipass = None``.
    """
    from scrinium import core

    meipass = tmp_path / "_MEI123456"
    werkzeug = meipass / "tools" / "meinsortierer"
    werkzeug.mkdir(parents=True)
    (werkzeug / "__init__.py").write_text(
        'NAME = "Meinsortierer"\ndef starte():\n    pass\n', encoding="utf-8")

    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(core.sys, "executable",
                        str(tmp_path / "Scrinium.exe"), raising=False)

    gefunden = core.tools_dir()
    assert os.path.normcase(gefunden) == os.path.normcase(str(meipass / "tools")), (
        f"tools_dir() sucht nicht in _MEIPASS: {gefunden}")

    namen = [w.name.lower() for w in core.find_tools()]
    assert any("meinsortierer" in n for n in namen), namen


def test_tools_dir_prefers_meipass_over_the_exe_folder(tmp_path, monkeypatch):
    """Both folders present: the bundled one wins."""
    from scrinium import core

    meipass = tmp_path / "mei"
    (meipass / "tools" / "gebunden").mkdir(parents=True)
    neben_exe = tmp_path / "neben"
    (neben_exe / "tools" / "dazugelegt").mkdir(parents=True)

    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(core.sys, "executable",
                        str(neben_exe / "Scrinium.exe"), raising=False)

    assert os.path.normcase(core.tools_dir()) == \
        os.path.normcase(str(meipass / "tools"))


# --------------------------------------------------------------------------
# 4. the settings button
# --------------------------------------------------------------------------
def test_texts_sag_takes_only_one_argument():
    """sag(key, **platzhalter) - only ONE positional argument.

    ``texts.sag("einstellungen.titel", "Einstellungen")`` raises
    TypeError. In open_settings this sat inside the try block, the error
    was swallowed, and the "Einstellungen" button did nothing.
    """
    import inspect

    from scrinium import texts

    parameter = inspect.signature(texts.sag).parameters
    positional = [p for p in parameter.values()
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    assert len(positional) == 1, (
        f"sag() hat jetzt {len(positional)} positionale Parameter - "
        f"die Aufrufe im Projekt pruefen")


def test_no_sag_call_uses_two_positional_arguments():
    """No call in the project may pass two positional arguments."""
    treffer = []
    for dp, dn, fn in os.walk(SCRINIUM):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            if not f.endswith(".py") or f == "texts.py":
                continue
            p = os.path.join(dp, f)
            for i, z in enumerate(open(p, encoding="utf-8"), 1):
                for m in re.finditer(r"\bsag\((.*?)\)", z):
                    teile = [t for t in m.group(1).split(",") if t.strip()]
                    if len(teile) > 1 and "=" not in teile[1]:
                        treffer.append(f"{os.path.basename(p)}:{i}  {z.strip()[:60]}")
    assert not treffer, (
        "sag() wird mit zwei positionalen Argumenten gerufen - das wirft "
        f"TypeError:\n  " + "\n  ".join(treffer))


def test_open_settings_opens_a_window(monkeypatch):
    """The button must really create a window.

    Without a real window: ``create_window`` is replaced and must be
    called with the right title and settings.html. Before, this returned
    '' here without anything happening.
    """
    import sys as _sys
    import types

    from scrinium import bridge

    gerufen = {}

    def create_window(titel, *args, **kwargs):
        gerufen["titel"] = titel
        gerufen["args"] = args
        return types.SimpleNamespace()

    fake = types.ModuleType("webview")
    fake.create_window = create_window
    fake.start = lambda *a, **k: None
    fake.FileDialog = type("FileDialog", (), {"FOLDER": 20, "OPEN": 10})
    monkeypatch.setitem(_sys.modules, "webview", fake)
    monkeypatch.setattr(bridge, "_window", lambda: object())
    monkeypatch.setattr(bridge, "_settings_html", lambda: os.path.join(
        SCRINIUM, "settings.html"))

    ergebnis = bridge.open_settings()
    assert ergebnis == "offen", (
        f"open_settings() gab {ergebnis!r} zurueck - der Knopf bleibt stumm")
    assert gerufen.get("titel") == "Einstellungen", (
        f"falscher Fenstertitel: {gerufen.get('titel')!r}")


def test_open_settings_says_so_when_the_file_is_missing(monkeypatch, capsys):
    """If settings.html is missing, the log must say so - not stay silent."""
    import sys as _sys
    import types

    from scrinium import bridge

    fake = types.ModuleType("webview")
    fake.create_window = lambda *a, **k: None
    monkeypatch.setitem(_sys.modules, "webview", fake)
    monkeypatch.setattr(bridge, "_window", lambda: object())
    monkeypatch.setattr(bridge, "_settings_html", lambda: "")

    assert bridge.open_settings() == ""
    assert "settings.html" in capsys.readouterr().out


# --------------------------------------------------------------------------
# 5. the startup race with pywebview
# --------------------------------------------------------------------------
def test_bereit_waits_for_a_method_not_just_the_object():
    """Regression: "API.state is not a function" in the packaged exe.

    pywebview sets `window.pywebview.api` in TWO steps: first an empty
    object, then - in a separate thread - the methods. Whoever waits only
    for the object catches the empty intermediate state.

    From source the race was won by chance, in the exe never. Therefore a
    known method must be checked for.
    """
    js = js_teil("window.html")
    i = js.find("function bereit()")
    assert i > 0, "bereit() nicht gefunden"
    block = js[i:i + 900]

    assert "typeof window.pywebview.api.state === 'function'" in block, (
        "bereit() prueft nicht, ob eine Methode schon da ist - dann kann "
        "es den leeren Zwischenstand erwischen")
    assert "function fertig()" in block, "die Pruefung fehlt"


def test_no_pseudo_element_uses_the_icon_font():
    """An icon glyph in ::after becomes visible as TEXT.

    `content: 'expand_more'` with the icon font showed the word "more"
    above "Deutsch" in the window - the font does not apply inside a
    pseudo element.
    """
    html = lies("scrinium", "window.html")
    css = html[html.find("<style>"):html.find("</style>")]
    for m in re.finditer(r"::(?:after|before)\s*\{([^}]*)\}", css):
        rumpf = m.group(1)
        assert "Material Symbols" not in rumpf, (
            "Icon-Schrift in einem Pseudo-Element - das wird als Text "
            f"sichtbar: {rumpf.strip()[:80]}")


def test_language_field_has_a_visible_arrow():
    """The select field needs an arrow, otherwise it looks like plain text."""
    html = lies("scrinium", "window.html")
    css = html[html.find("<style>"):html.find("</style>")]
    assert ".wahl-wrap::after" in css
    block = css[css.find(".wahl-wrap::after"):]
    block = block[:block.find("}")]
    assert "border-top" in block or "border-right" in block, (
        "der Pfeil ist kein Dreieck und kein Chevron - dann braucht er eine Schrift")


def test_every_settings_label_exists_and_is_delivered():
    """Regression: raw keys appeared in the settings window.

    `settings_texts()` delivered only a hardcoded list of 20 keys;
    `settings.html` asked for more. `sag()` then returns the key itself -
    the window showed "einstellungen.hinweis_regeln" instead of the
    translated label.

    Both are checked: the key exists in the language files AND
    `settings_texts()` also delivers it.
    """
    from scrinium import bridge, texts

    # `all_keys()` reads the loaded texts - without a loaded language the
    # list is empty. So load explicitly here, otherwise the result depends
    # on whether another test called set_language before. A test that only
    # passes in company is worthless.
    texts.set_language("de")

    js = js_teil("settings.html")
    gefordert = sorted(set(re.findall(
        r"sag[st]?\(['\"]((?:einstellungen|fenster)\.[\w.]+)", js)))
    assert gefordert, "keine Textschluessel in settings.html gefunden"

    alle = set(texts.all_keys())
    assert alle, "all_keys() ist leer - Sprache nicht geladen?"
    fehlend = [k for k in gefordert if k not in alle]
    assert not fehlend, (
        f"diese Schluessel fehlen in den Sprachdateien und erscheinen im "
        f"Fenster als roher Text: {fehlend}")

    for sprache in ("de", "en"):
        geliefert = bridge.settings_texts(sprache)
        nicht_geliefert = [k for k in gefordert if k not in geliefert]
        assert not nicht_geliefert, (
            f"{sprache}: settings_texts liefert diese Schluessel nicht: "
            f"{nicht_geliefert}")


def test_language_files_have_the_same_keys():
    """Both languages must have the same keys.

    If one is missing, the window shows the raw key for that language -
    and only for that one, which is easily overlooked.
    """
    import importlib

    def schluessel(sprache: str) -> set:
        modul = importlib.import_module(f"scrinium.sprache.{sprache}")
        for name in dir(modul):
            wert = getattr(modul, name)
            if isinstance(wert, dict) and wert and all(
                    isinstance(k, str) for k in wert):
                return set(wert)
        return set()

    de, en = schluessel("de"), schluessel("en")
    assert de, "keine Texte in de.py gefunden"
    assert de == en, (
        f"nur in de: {sorted(de - en)}; nur in en: {sorted(en - de)}")


def test_tools_dir_finds_the_bundled_sorter():
    """The bundled tool must be found in the source tree."""
    from scrinium import core

    gefunden = core.find_tools()
    namen = [w.name.lower() for w in gefunden]
    assert gefunden, f"keine Werkzeuge in {core.tools_dir()}"
    assert any("sort" in n or "download" in n for n in namen), namen


def test_tools_dir_does_not_create_folders_in_meipass():
    """_MEIPASS is a temp folder - nothing may be created there."""
    quelle = lies("scrinium", "core.py")
    block = quelle[quelle.find("def tools_dir"):]
    block = block[:block.find("\ndef ")]
    # makedirs may only sit in the last branch, after the search
    i_mkdir = block.find("makedirs")
    i_such = block.find("for pfad in kandidaten")
    assert i_such > 0 and i_mkdir > i_such, (
        "makedirs laeuft vor der Suche - das legt Ordner in _MEIPASS an")


def test_result_card_reads_the_documented_action_key():
    """``starte()`` returns ``actions``; the html read ``aktionen``.

    Result: the undo button was never rendered because the list was
    always undefined.
    """
    html = lies("scrinium", "window.html")
    assert "result.actions" in html, "window.html liest nicht result.actions"
    assert "result.aktionen" not in html
    assert "API.action(" in html, "Rueckgaengig ruft nicht API.action()"
