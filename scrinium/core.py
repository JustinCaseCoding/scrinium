
from __future__ import annotations

import importlib.util
import os
import sys
import traceback
from dataclasses import dataclass, field
from typing import Any

ERFORDERLICH = ("__init__.py",)


def base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tools_dir() -> str:
    kandidaten = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            kandidaten.append(os.path.join(meipass, "tools"))
        kandidaten.append(os.path.join(os.path.dirname(sys.executable),
                                       "tools"))
    kandidaten.append(os.path.join(base_dir(), "tools"))

    for pfad in kandidaten:
        if os.path.isdir(pfad):
            return pfad

    os.makedirs(kandidaten[-1], exist_ok=True)
    return kandidaten[-1]


@dataclass
class Tool:

    folder: str
    name: str
    modul: Any = None
    beta: bool = False
    fehler: str = ""

    @property
    def path(self) -> str:
        if self.folder not in sys.path:
            sys.path.insert(0, self.folder)
        return self.folder

    @property
    def id(self) -> str:
        return os.path.basename(self.folder).lstrip("_")

    def check(self) -> tuple[bool, str]:
        if self.fehler:
            return False, self.fehler
        pruef = getattr(self.modul, "check", None)
        if not callable(pruef):
            return True, ""
        try:
            result = pruef()
        except Exception:
            return False, "check() ist abgestuerzt"
        if isinstance(result, tuple) and len(result) == 2:
            return bool(result[0]), str(result[1])
        return bool(result), ""

    def starte(self) -> dict:
        if self.fehler:
            return _ergebnis("Kann nicht starten: " + self.fehler, fehler=True)

        starte = getattr(self.modul, "starte", None)
        if not callable(starte):
            return _ergebnis(
                f"'{self.name}' hat keine starte()-Funktion.", fehler=True)

        try:
            roh = starte()
        except Exception:
            self.fehler = traceback.format_exc(limit=2).strip().splitlines()[-1]
            return _ergebnis(f"'{self.name}' ist abgestuerzt: {self.fehler}",
                             fehler=True)

        if not isinstance(roh, dict):
            return _ergebnis(
                f"'{self.name}' hat das falsche Format zurueckgegeben.", fehler=True)
        return _normalisiere(roh)


def _ergebnis(text: str, actions=None, data=None, fehler: bool = False) -> dict:
    return {"text": text, "actions": list(actions or []),
            "data": dict(data or {}), "fehler": fehler}


def _normalisiere(roh: dict) -> dict:
    text = roh.get("text")
    if not isinstance(text, str) or not text.strip():
        return _ergebnis("Tool hat keinen Text zurueckgegeben.", fehler=True)

    actions = roh.get("actions") or []
    if not isinstance(actions, (list, tuple)):
        actions = []

    saubere_aktionen = []
    for a in actions:
        if isinstance(a, (str, bytes)):
            continue
        try:
            beschriftung, kennung = a[0], a[1]
        except (TypeError, IndexError, KeyError):
            continue
        saubere_aktionen.append((str(beschriftung), kennung))

    data = roh.get("data")
    return _ergebnis(text, saubere_aktionen,
                     data if isinstance(data, dict) else {},
                     bool(roh.get("fehler")))


def _lade(folder: str) -> Tool:
    init = os.path.join(folder, "__init__.py")
    wc = Tool(folder=os.path.basename(folder), name=os.path.basename(folder))
    wc.folder = folder

    try:
        spec = importlib.util.spec_from_file_location(
            f"scrinium_tool_{wc.id}", init)
        if spec is None or spec.loader is None:
            wc.fehler = "kein Python-Modul"
            return wc
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
    except Exception:
        wc.fehler = traceback.format_exc(limit=1).strip().splitlines()[-1]
        return wc

    wc.modul = modul
    wc.name = str(getattr(modul, "NAME", wc.id))
    wc.beta = bool(getattr(modul, "BETA", False))
    return wc


def find_tools(folder: str | None = None) -> list[Tool]:
    gefunden = _finde_in(folder or tools_dir())

    from .settings import Settings

    try:
        e = Settings.laden()
    except Exception:
        e = None

    if e is not None:
        bekannt = {os.path.normcase(w.folder) for w in gefunden}
        for eintrag in e.eigene_werkzeuge:
            pfad = eintrag.get("pfad") if isinstance(eintrag, dict) else None
            if not pfad or not os.path.isdir(pfad):
                continue
            if os.path.normcase(os.path.abspath(pfad)) in bekannt:
                continue
            gefunden.append(_lade(pfad))
            bekannt.add(os.path.normcase(os.path.abspath(pfad)))

    gefunden.sort(key=lambda w: w.name.lower())
    return gefunden


def _finde_in(basis: str) -> list[Tool]:
    gefunden: list[Tool] = []

    try:
        eintraege = sorted(os.listdir(basis))
    except OSError:
        return gefunden

    for eintrag in eintraege:
        path = os.path.join(basis, eintrag)
        if not os.path.isdir(path):
            continue
        if eintrag.startswith((".", "__")):
            continue
        if not os.path.isfile(os.path.join(path, ERFORDERLICH[0])):
            continue
        gefunden.append(_lade(path))

    return gefunden


def reload_tools() -> list[Tool]:
    for name in [n for n in sys.modules if n.startswith("scrinium_tool_")]:
        del sys.modules[name]
    return find_tools()


def tool_names() -> list[str]:
    return [w.name for w in find_tools()]


if __name__ == "__main__":
    print(f"Tools in {tools_dir()}:")
    for w in find_tools():
        state = "bereit" if w.check()[0] else f"blockiert: {w.check()[1]}"
        print(f"  {'[beta]' if w.beta else '      '} {w.name:<26} {state}")
    if not find_tools():
        print("  (keine)")