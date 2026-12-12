
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from logic.rules import (                     # noqa: E402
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
        return False, say("downloadsorter.kein_ordner")
    if not os.path.isdir(folder):
        return False, say("downloadsorter.ordner_fehlt", folder=folder)
    return True, ""


def start() -> dict:
    ok, why = check()
    if not ok:
        return {"text": why, "actions": [], "data": {}, "fehler": True}

    folder = settings().downloads_folder
    plan = plan_folder(folder, settings())
    if not plan or not plan.files:
        return {
            "text": say("downloadsorter.keine_dateien"),
            "actions": [],
            "data": {"skipped": len(plan.skipped) if plan else 0},
        }

    run = apply_plan(plan)
    if run.error:
        return {
            "text": say("fehler.allgemein", grund=run.error),
            "actions": [], "data": {}, "fehler": True,
        }

    text = say("downloadsorter.fertig", anzahl=len(run.moved))

    actions = []
    if run.run_id:
        actions.append((say("downloadsorter.rueckgaengig"), run.run_id))

    return {
        "text": text,
        "actions": actions,
        "data": {
            "moved": len(run.moved),
            "skipped": len(plan.skipped),
            "folder": folder,
            "run_id": run.run_id,
        },
    }


starte = start


def preview() -> dict:
    ok, why = check()
    if not ok:
        return {"dateien": [], "geprueft": 0, "fehler": why}

    plan = plan_folder(settings().downloads_folder, settings())
    if not plan:
        return {"dateien": [], "geprueft": 0}

    items = []
    for path in plan.files:
        name = os.path.basename(path.src)
        dst_dir = ""
        try:
            dst_dir = os.path.basename(os.path.dirname(path.dst))
        except OSError:
            pass
        items.append({
            "name": name,
            "ziel": dst_dir,
            "grund": "",
            "size": path.size,
        })

    for name, why in plan.skipped:
        if name.startswith("("):
            continue
        items.append({
            "name": name, "ziel": "", "grund": why, "size": 0,
        })

    return {"dateien": items, "geprueft": len(items),
            "moved": len(plan.files),
            "skipped": len(plan.skipped)}


def run_action(run_id: str) -> dict:
    run = last_run()
    if run is None or run.run_id != run_id:
        return {"text": "Dieser Run laesst sich nicht mehr rueckgaengig machen.",
                "actions": [], "data": {}, "fehler": True}

    count, errors = undo_run(run_id)
    return {
        "text": say("downloadsorter.zurueck_fertig", anzahl=count),
        "actions": [],
        "data": {"restored": count, "errors": errors},
    }


def say(key: str, **tokens) -> str:
    try:
        from scrinium import texts
        return texts.say(key, **tokens)
    except Exception:
        return f'<{key}>'


def history(limit: int = 20) -> list:
    return list_runs(limit)


def last_action() -> Run | None:
    return last_run()


def undo(run_id: str) -> dict:
    count, errors = undo_run(run_id)
    return {
        "text": say("downloadsorter.zurueck_fertig", anzahl=count),
        "actions": [],
        "data": {"restored": count, "errors": errors},
    }


if __name__ == "__main__":
    import json

    ok, why = check()
    result = start() if ok else {"text": why, "actions": [], "data": {}}
    print(json.dumps({"ok": ok, "reason": why, "result": result},
                     indent=2, ensure_ascii=False))
