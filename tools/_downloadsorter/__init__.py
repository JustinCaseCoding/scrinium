
from __future__ import annotations

import os
import sys

_HIER = os.path.dirname(os.path.abspath(__file__))
if _HIER not in sys.path:
    sys.path.insert(0, _HIER)

from logik.regeln import (                    # noqa: E402
    plan_folder,
    apply_plan,
    settings,
    list_runs,
    last_run,
    undo_run,
    Run,
    CATEGORIES,
)

NAME = "Downloads-Sortierer"
BETA = False


def categories() -> list:
    return list(CATEGORIES)


def check() -> tuple:
    folder = settings().downloads_folder
    if not folder:
        return False, spr("downloadsorter.kein_ordner")
    if not os.path.isdir(folder):
        return False, spr("downloadsorter.ordner_fehlt", folder=folder)
    return True, ""


def starte() -> dict:
    ok, grund = check()
    if not ok:
        return {"text": grund, "actions": [], "data": {}, "fehler": True}

    folder = settings().downloads_folder
    plan = plan_folder(folder, settings())
    if not plan or not plan.dateien:
        return {
            "text": spr("downloadsorter.keine_dateien"),
            "actions": [],
            "data": {"skipped": len(plan.skipped) if plan else 0},
        }

    lauf = apply_plan(plan)
    if lauf.fehler:
        return {
            "text": spr("fehler.allgemein", grund=lauf.fehler),
            "actions": [], "data": {}, "fehler": True,
        }

    text = spr("downloadsorter.fertig", anzahl=len(lauf.moved))

    actions = []
    if lauf.run_id:
        actions.append((spr("downloadsorter.rueckgaengig"), lauf.run_id))

    return {
        "text": text,
        "actions": actions,
        "data": {
            "moved": len(lauf.moved),
            "skipped": len(plan.skipped),
            "folder": folder,
            "run_id": lauf.run_id,
        },
    }


def preview() -> dict:
    ok, grund = check()
    if not ok:
        return {"dateien": [], "geprueft": 0, "fehler": grund}

    plan = plan_folder(settings().downloads_folder, settings())
    if not plan:
        return {"dateien": [], "geprueft": 0}

    dateien = []
    for path in plan.dateien:
        name = os.path.basename(path.quelle)
        ziel_ordner = ""
        try:
            ziel_ordner = os.path.basename(os.path.dirname(path.ziel))
        except OSError:
            pass
        dateien.append({
            "name": name,
            "ziel": ziel_ordner,
            "grund": "",
            "size": path.size,
        })

    for name, grund in plan.skipped:
        if name.startswith("("):
            continue
        dateien.append({
            "name": name, "ziel": "", "grund": grund, "size": 0,
        })

    return {"dateien": dateien, "geprueft": len(dateien),
            "moved": len(plan.dateien),
            "skipped": len(plan.skipped)}


def run_action(kennung: str) -> dict:
    lauf = last_run()
    if lauf is None or lauf.run_id != kennung:
        return {"text": "Dieser Run laesst sich nicht mehr rueckgaengig machen.",
                "actions": [], "data": {}, "fehler": True}

    anzahl, fehler = undo_run(kennung)
    return {
        "text": spr("downloadsorter.zurueck_fertig", anzahl=anzahl),
        "actions": [],
        "data": {"restored": anzahl, "errors": fehler},
    }


def spr(key: str, **platzhalter) -> str:
    try:
        from scrinium import texts
        return texts.sag(key, **platzhalter)
    except Exception:
        return f'<{key}>'


def verlauf(anzahl: int = 20) -> list:
    return list_runs(anzahl)


def last_action() -> Run | None:
    return last_run()


def undo(run_id: str) -> dict:
    anzahl, fehler = undo_run(run_id)
    return {
        "text": spr("downloadsorter.zurueck_fertig", anzahl=anzahl),
        "actions": [],
        "data": {"restored": anzahl, "errors": fehler},
    }


if __name__ == "__main__":
    import json

    ok, grund = check()
    result = starte() if ok else {"text": grund, "actions": [], "data": {}}
    print(json.dumps({"ok": ok, "grund": grund, "result": result},
                     indent=2, ensure_ascii=False))