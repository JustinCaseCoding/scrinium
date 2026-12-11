"""Installs ``.tool`` packages: a zip with ``tool.json`` and ``__init__.py``.

A package is unpacked into ``%APPDATA%\\Scrinium\\tools\\<id>`` and then
registered like any hand-added tool folder. Nothing is executed during the
install - the frame only reads the manifest and the entry file.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile

# ".tool" is the format; ".tol" stays readable for old packages only.
ENDUNGEN = (".tool", ".tol")

ERLAUBT = (".py", ".json", ".md", ".txt", ".svg", ".png", ".ico", ".csv")

PFLICHT = ("id", "name", "version")

MAX_PAKET = 8 * 1024 * 1024


def _sicher(rel: str) -> bool:
    """No absolute paths, no drive letters, no .., no backslashes."""
    if not rel or rel.startswith("/") or "\\" in rel or ":" in rel:
        return False
    return ".." not in rel.split("/")


def _wurzel(namen: list[str]) -> str:
    """A package may keep everything in one top folder; that folder goes away."""
    if not namen:
        return ""
    erst = {n.split("/")[0] for n in namen}
    if len(erst) == 1 and all("/" in n for n in namen):
        return erst.pop() + "/"
    return ""


def _relativ(namen: list[str], wurzel: str) -> list[str]:
    rel = []
    for name in namen:
        kurz = name[len(wurzel):] if wurzel and name.startswith(wurzel) else name
        rel.append(kurz)
    return rel


def pruefen(pfad: str) -> tuple[bool, str, dict]:
    """Reads the manifest without unpacking. Returns (ok, meldung, manifest)."""
    pfad = str(pfad or "").strip()
    if not pfad or not os.path.isfile(pfad):
        return False, "DATEI FEHLT", {}
    if os.path.getsize(pfad) > MAX_PAKET:
        return False, "PAKET ZU GROSS", {}
    if not zipfile.is_zipfile(pfad):
        return False, "KEIN PAKET", {}

    try:
        with zipfile.ZipFile(pfad) as zf:
            namen = [i.filename for i in zf.infolist() if not i.is_dir()]
            if sum(i.file_size for i in zf.infolist()) > MAX_PAKET * 4:
                return False, "PAKET ZU GROSS", {}
            wurzel = _wurzel(namen)
            rel = _relativ(namen, wurzel)
            if not all(_sicher(r) for r in rel):
                return False, "UNSICHERER PFAD", {}
            if not all(os.path.splitext(r)[1].lower() in ERLAUBT for r in rel):
                return False, "UNERLAUBTE DATEI", {}
            if "tool.json" not in rel:
                return False, "KEIN MANIFEST", {}
            if "__init__.py" not in rel:
                return False, "KEIN WERKZEUG", {}
            roh = zf.read(wurzel + "tool.json")
    except (OSError, zipfile.BadZipFile) as exc:
        return False, "NICHT LESBAR", {"fehler": str(exc)}

    try:
        manifest = json.loads(roh.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False, "KEIN MANIFEST", {}

    if not isinstance(manifest, dict):
        return False, "KEIN MANIFEST", {}
    for feld in PFLICHT:
        if not str(manifest.get(feld, "")).strip():
            return False, "MANIFEST UNVOLLSTAENDIG", {"feld": feld}

    kennung = str(manifest["id"]).strip()
    if not kennung.replace("_", "").replace("-", "").isalnum():
        return False, "MANIFEST UNVOLLSTAENDIG", {"feld": "id"}
    return True, "OK", manifest


def installieren(pfad: str, ziel_basis: str) -> dict:
    """Unpacks a package into ``ziel_basis/<id>`` and returns the result."""
    ok, meldung, manifest = pruefen(pfad)
    if not ok:
        return {"ok": False, "meldung": meldung, "manifest": manifest}

    kennung = str(manifest["id"]).strip()
    ziel = os.path.join(ziel_basis, kennung)
    if os.path.isdir(ziel):
        return {"ok": False, "meldung": "SCHON INSTALLIERT",
                "pfad": ziel, "manifest": manifest}

    os.makedirs(ziel_basis, exist_ok=True)
    zwischen = tempfile.mkdtemp(prefix=".tol_", dir=ziel_basis)
    try:
        with zipfile.ZipFile(pfad) as zf:
            namen = [i.filename for i in zf.infolist() if not i.is_dir()]
            wurzel = _wurzel(namen)
            for name in namen:
                kurz = name[len(wurzel):] if wurzel and name.startswith(wurzel) else name
                if not _sicher(kurz) or kurz.startswith("__pycache__"):
                    continue
                ziel_datei = os.path.join(zwischen, kurz.replace("/", os.sep))
                os.makedirs(os.path.dirname(ziel_datei), exist_ok=True)
                with zf.open(name) as quelle, open(ziel_datei, "wb") as senke:
                    shutil.copyfileobj(quelle, senke)
        os.replace(zwischen, ziel)
    except (OSError, zipfile.BadZipFile) as exc:
        shutil.rmtree(zwischen, ignore_errors=True)
        return {"ok": False, "meldung": "NICHT LESBAR", "fehler": str(exc)}

    return {
        "ok": True,
        "meldung": "OK",
        "pfad": ziel,
        "id": kennung,
        "name": str(manifest.get("name", kennung)),
        "version": str(manifest.get("version", "")),
        "beta": bool(manifest.get("beta", False)),
        "manifest": manifest,
    }


def packen(quelle: str, ziel_paket: str, version: str = "1.0.0") -> str:
    """Packs a tool folder into a ``.tool`` file - used by tests and tooling.

    A ``tool.json`` inside the folder wins over the generated one, so a tool
    can carry its own id, name and source. The version argument still
    overrides the version in that file.
    """
    quelle = os.path.abspath(quelle)
    name = os.path.basename(quelle.rstrip(os.sep)).lstrip("_")
    manifest = {"id": name, "name": name, "version": version}
    eigenes = os.path.join(quelle, "tool.json")
    if os.path.isfile(eigenes):
        try:
            with open(eigenes, encoding="utf-8") as fh:
                roh = json.load(fh)
            if isinstance(roh, dict):
                manifest.update(roh)
        except (OSError, ValueError):
            pass
    manifest["version"] = version

    os.makedirs(os.path.dirname(os.path.abspath(ziel_paket)), exist_ok=True)
    with zipfile.ZipFile(ziel_paket, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{name}/tool.json",
                    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        for wurzel, _ordner, dateien in os.walk(quelle):
            for datei in sorted(dateien):
                if datei.endswith(".pyc") or "__pycache__" in wurzel:
                    continue
                voll = os.path.join(wurzel, datei)
                rel = os.path.relpath(voll, quelle).replace(os.sep, "/")
                if rel == "tool.json":
                    continue
                if os.path.splitext(datei)[1].lower() not in ERLAUBT:
                    continue
                zf.write(voll, f"{name}/{rel}")
    return ziel_paket
