"""Tools and own sorting rules in the settings.

Regression that occurred here and must not happen again:

`werkzeug_hinzufuegen` searched for the text ``def start`` and thereby
rejected the bundled sorter - its function is called ``starte``. A user
adding an own tool would have received "KEIN WERKZEUG" although it is
one.

Both are covered here: `start` and `starte` are valid, anything without
a start function is not.
"""

from __future__ import annotations

import json

import pytest

from scrinium.settings import Settings


# --------------------------------------------------------------------------
# own rules
# --------------------------------------------------------------------------
def test_regel_bekommt_einen_punkt():
    e = Settings.standard()
    regel = e.regel_hinzufuegen("endung", "xyz", "Dokumente")
    assert regel == {"art": "endung", "wert": ".xyz", "ziel": "Dokumente"}


def test_regel_ignoriert_gross_klein():
    e = Settings.standard()
    regel = e.regel_hinzufuegen("ENDUNG", ".ABC", "Bilder")
    assert regel["wert"] == ".abc"
    assert regel["art"] == "endung"


def test_muster_bekommt_keinen_punkt():
    e = Settings.standard()
    regel = e.regel_hinzufuegen("muster", "rechnung*", "Dokumente")
    assert regel["wert"] == "rechnung*"
    assert regel["art"] == "muster"


@pytest.mark.parametrize("art,wert,ziel", [
    ("unsinn", "q", "Z"),
    ("endung", "", "Z"),
    ("muster", "", "Z"),
    ("endung", "q", ""),
])
def test_unsinnige_regeln_werden_abgelehnt(art, wert, ziel):
    e = Settings.standard()
    assert e.regel_hinzufuegen(art, wert, ziel) is None
    assert e.sortier_regeln == []


def test_doppelte_regel_nicht_zweimal():
    e = Settings.standard()
    e.regel_hinzufuegen("endung", "dup", "Z")
    e.regel_hinzufuegen("endung", ".dup", "Z")
    assert len(e.sortier_regeln) == 1


def test_regel_entfernen():
    e = Settings.standard()
    e.regel_hinzufuegen("endung", "xyz", "Dokumente")
    assert e.regel_entfernen("endung", ".xyz") is True
    assert e.sortier_regeln == []
    assert e.regel_entfernen("endung", ".xyz") is False


def test_regeln_ueberleben_neuladen(tmp_path, monkeypatch):
    """Regression: Settings.laden() silently discarded list fields."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    e = Settings.standard()
    e.regel_hinzufuegen("endung", "qqq", "Dokumente")
    e.regel_hinzufuegen("muster", "rechnung*", "Bilder")
    e.speichern()

    neu = Settings.laden()
    assert len(neu.sortier_regeln) == 2
    wert = {r["wert"] for r in neu.sortier_regeln}
    assert wert == {".qqq", "rechnung*"}


def test_werkzeugliste_ueberlebt_neuladen(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    e = Settings.standard()
    e.eigene_werkzeuge.append({"pfad": "C:/x/mein", "name": "mein",
                               "quelle": "nutzer"})
    e.speichern()
    assert len(Settings.laden().eigene_werkzeuge) == 1


def test_kaputte_typen_werden_ignoriert(tmp_path, monkeypatch):
    """The file must not turn into a broken structure."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    e = Settings.standard()
    pfad = e.speichern()

    with open(pfad, "w", encoding="utf-8") as fh:
        json.dump({"language": 42,                 # int instead of str
                   "downloads_min_age": "viel",    # text instead of int
                   "sortier_regeln": "keine liste",  # str instead of list
                   "eigene_werkzeuge": {"a": 1},  # dict instead of list
                   "tools_enabled": ["x"]}, fh)   # list instead of dict
    # dict instead of list: lad() must discard it instead of crashing
    neu = Settings.laden()
    assert neu.language == "de"               # default kept
    assert neu.downloads_min_age == 30
    assert neu.sortier_regeln == []
    assert isinstance(neu.eigene_werkzeuge, list)
    assert neu.tools_enabled == {}            # list discarded


# --------------------------------------------------------------------------
# own tools
# --------------------------------------------------------------------------
def _werkzeug(ordner, inhalt):
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "__init__.py").write_text(inhalt, encoding="utf-8")
    return str(ordner)


@pytest.mark.parametrize("start_funktion", [
    'NAME = "A"\ndef starte():\n    pass\n',
    'NAME = "B"\ndef start():\n    pass\n',
    'NAME = "C"\n\ndef starte():\n    return {}\n',
])
def test_start_und_starte_gueltig(tmp_path, start_funktion):
    """Regression: only "def start" was searched for.

    The bundled sorter names its function `starte`. After the bug every
    real tool was rejected as "KEIN WERKZEUG".
    """
    ordner = _werkzeug(tmp_path / "w" / "mein", start_funktion)
    e = Settings.standard()
    assert e.werkzeug_hinzufuegen(ordner) == "OK"
    assert len(e.eigene_werkzeuge) == 1


@pytest.mark.parametrize("inhalt", [
    "",                                              # empty file
    'X = 1\ndef hilfe():\n    pass\n',              # no start function
    'def starte():\n    pass\n',                     # no NAME
    "nur Text, kein Code",                          # free text
])
def test_kein_werkzeug_wird_abgewiesen(tmp_path, inhalt):
    ordner = _werkzeug(tmp_path / "w" / "quatsch", inhalt)
    e = Settings.standard()
    assert e.werkzeug_hinzufuegen(ordner) == "KEIN WERKZEUG"
    assert e.eigene_werkzeuge == []


def test_fehlender_ordner(tmp_path):
    e = Settings.standard()
    assert e.werkzeug_hinzufuegen(str(tmp_path / "gibtsnicht")) == "ORDNER FEHLT"
    assert e.werkzeug_hinzufuegen("") == "ORDNER FEHLT"


def test_ordner_ohne_init_py(tmp_path):
    ordner = tmp_path / "leer"
    ordner.mkdir()
    e = Settings.standard()
    assert e.werkzeug_hinzufuegen(str(ordner)) == "KEIN WERKZEUG"


def test_gleiches_werkzeug_nicht_zweimal(tmp_path):
    ordner = _werkzeug(tmp_path / "w" / "mein", 'NAME = "A"\ndef starte():\n    pass\n')
    e = Settings.standard()
    assert e.werkzeug_hinzufuegen(ordner) == "OK"
    assert e.werkzeug_hinzufuegen(ordner) == "SCHON DABEI"
    assert len(e.eigene_werkzeuge) == 1


def test_werkzeug_entfernen(tmp_path):
    ordner = _werkzeug(tmp_path / "w" / "mein", 'NAME = "A"\ndef starte():\n    pass\n')
    e = Settings.standard()
    e.werkzeug_hinzufuegen(ordner)
    assert e.werkzeug_entfernen(ordner) is True
    assert e.eigene_werkzeuge == []
    assert e.werkzeug_entfernen(ordner) is False


def test_zielordner_wird_nie_uebersetzt(tmp_path, monkeypatch):
    """The physical folder names stay German, always."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    e = Settings.standard()
    e.regel_hinzufuegen("endung", "xyz", "Präsentationen")
    e.speichern()
    neu = Settings.laden()
    assert neu.sortier_regeln[0]["ziel"] == "Präsentationen"


def test_tool_schalter_ueberlebt_neuladen(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    e = Settings.standard()
    e.toggle_tool("downloadsorter", False)
    e.speichern()
    assert Settings.laden().tool_is_enabled("downloadsorter") is False

    # on by default
    assert Settings.standard().tool_is_enabled("neuwerkzeug") is True
