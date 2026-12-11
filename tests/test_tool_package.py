"""The .tool package format: manifest checks, path safety, installation."""

from __future__ import annotations

import json
import os
import zipfile

import pytest

from scrinium import paket

MANIFEST = {"id": "beispiel", "name": "Beispiel", "version": "1.0.0"}

WERKZEUG = '''
NAME = "Beispiel"
BETA = False

def starte(state):
    return {"text": "hallo", "actions": [], "data": {}}

def preview(wid, state):
    return {"text": "vorschau", "actions": [], "data": {}}
'''


def baue(tmp_path, eintraege, name="paket.tol"):
    pfad = tmp_path / name
    with zipfile.ZipFile(pfad, "w") as zf:
        for datei, inhalt in eintraege.items():
            zf.writestr(datei, inhalt)
    return str(pfad)


def gueltig(tmp_path, wurzel="", manifest=None):
    eintraege = {
        f"{wurzel}tool.json": json.dumps(manifest or MANIFEST),
        f"{wurzel}__init__.py": WERKZEUG,
    }
    return baue(tmp_path, eintraege, name="gueltig.tol")


def test_valid_package_passes(tmp_path):
    ok, meldung, manifest = paket.pruefen(gueltig(tmp_path))
    assert ok is True
    assert meldung == "OK"
    assert manifest["id"] == "beispiel"


def test_single_top_folder_is_allowed(tmp_path):
    ok, _, manifest = paket.pruefen(gueltig(tmp_path, wurzel="beispiel/"))
    assert ok is True
    assert manifest["id"] == "beispiel"


def test_install_unpacks_next_to_others(tmp_path):
    ziel = tmp_path / "tools"
    ergebnis = paket.installieren(gueltig(tmp_path), str(ziel))

    assert ergebnis["ok"] is True
    assert ergebnis["id"] == "beispiel"
    assert os.path.isfile(os.path.join(ergebnis["pfad"], "__init__.py"))
    assert os.path.isfile(os.path.join(ergebnis["pfad"], "tool.json"))


def test_install_twice_is_refused(tmp_path):
    ziel = tmp_path / "tools"
    quelle = gueltig(tmp_path)
    assert paket.installieren(quelle, str(ziel))["ok"] is True

    zweite = paket.installieren(quelle, str(ziel))
    assert zweite["ok"] is False
    assert zweite["meldung"] == "SCHON INSTALLIERT"


def test_path_traversal_is_refused(tmp_path):
    pfad = baue(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": WERKZEUG,
        "../../boese.py": "print('nein')",
    })
    ok, meldung, _ = paket.pruefen(pfad)
    assert ok is False
    assert meldung == "UNSICHERER PFAD"


def test_foreign_file_types_are_refused(tmp_path):
    pfad = baue(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": WERKZEUG,
        "helfer.exe": "MZ",
    })
    ok, meldung, _ = paket.pruefen(pfad)
    assert ok is False
    assert meldung == "UNERLAUBTE DATEI"


def test_manifest_is_required(tmp_path):
    pfad = baue(tmp_path, {"__init__.py": WERKZEUG})
    ok, meldung, _ = paket.pruefen(pfad)
    assert ok is False
    assert meldung == "KEIN MANIFEST"


def test_entry_file_is_required(tmp_path):
    pfad = baue(tmp_path, {"tool.json": json.dumps(MANIFEST)})
    ok, meldung, _ = paket.pruefen(pfad)
    assert ok is False
    assert meldung == "KEIN WERKZEUG"


@pytest.mark.parametrize("feld", ["id", "name", "version"])
def test_manifest_fields_are_required(tmp_path, feld):
    manifest = dict(MANIFEST)
    manifest[feld] = ""
    pfad = gueltig(tmp_path, manifest=manifest)
    ok, meldung, details = paket.pruefen(pfad)
    assert ok is False
    assert meldung == "MANIFEST UNVOLLSTAENDIG"
    assert details["feld"] == feld


def test_id_must_be_plain(tmp_path):
    pfad = gueltig(tmp_path, manifest={"id": "../boese", "name": "X", "version": "1"})
    ok, meldung, details = paket.pruefen(pfad)
    assert ok is False
    assert meldung == "MANIFEST UNVOLLSTAENDIG"
    assert details["feld"] == "id"


def test_plain_file_is_no_package(tmp_path):
    pfad = tmp_path / "kein.tol"
    pfad.write_text("nur text")
    ok, meldung, _ = paket.pruefen(str(pfad))
    assert ok is False
    assert meldung == "KEIN PAKET"


def test_missing_file_is_reported(tmp_path):
    ok, meldung, _ = paket.pruefen(str(tmp_path / "gibtsnicht.tol"))
    assert ok is False
    assert meldung == "DATEI FEHLT"


def test_packen_roundtrip(tmp_path):
    quelle = tmp_path / "quellwerkzeug"
    quelle.mkdir()
    (quelle / "__init__.py").write_text(WERKZEUG)
    (quelle / "notiz.md").write_text("doku")
    (quelle / "bild.exe").write_text("MZ")

    paket_datei = paket.packen(str(quelle), str(tmp_path / "quellwerkzeug.tol"))
    ok, meldung, manifest = paket.pruefen(paket_datei)
    assert ok is True, meldung
    assert manifest["id"] == "quellwerkzeug"

    with zipfile.ZipFile(paket_datei) as zf:
        namen = zf.namelist()
    assert "quellwerkzeug/tool.json" in namen
    assert "quellwerkzeug/__init__.py" in namen
    assert not any(n.endswith(".exe") for n in namen)


def test_tool_is_the_canonical_suffix():
    assert paket.ENDUNGEN[0] == ".tool"
    # ".tol" stays readable for old packages only.
    assert ".tol" in paket.ENDUNGEN


def test_install_accepts_the_tool_suffix(tmp_path):
    ziel = tmp_path / "tools"
    quelle = baue(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": WERKZEUG,
    }, name="beispiel.tool")

    ergebnis = paket.installieren(quelle, str(ziel))
    assert ergebnis["ok"] is True, ergebnis["meldung"]
    assert ergebnis["id"] == "beispiel"
