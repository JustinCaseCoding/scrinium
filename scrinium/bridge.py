from __future__ import annotations
import json
import os
import sys
import threading
import time
from . import core, texts
from .settings import Settings, _standard_downloads
ZUSTAND = {'tools': [], 'settings': {}, 'running': None, 'result': None}
_FENSTER = None

def _window():
    return _FENSTER

def set_window(fenster_obj) -> None:
    global _FENSTER
    _FENSTER = fenster_obj

def _manifest(folder) -> dict:
    # tool.json is optional, so a missing or broken file is no error
    try:
        with open(os.path.join(folder, 'tool.json'), encoding='utf-8') as f:
            daten = json.load(f)
    except Exception:
        return {}
    if not isinstance(daten, dict):
        return {}
    return {k: str(daten[k]) for k in ('version', 'autor', 'author', 'sha256')
            if daten.get(k)}


def _read_state():
    settings = Settings.laden()
    texts.set_language(settings.language)
    gefunden = core.find_tools()
    ZUSTAND['tools'] = [dict(_manifest(w.folder),
                             id=w.id, name=w.name, beta=w.beta, fehler=w.fehler,
                             an=settings.tool_is_enabled(w.id),
                             bereit=w.check()[0], grund=w.check()[1]) for w in gefunden]
    ZUSTAND['settings'] = {'language': settings.language, 'downloads_folder': settings.downloads_folder, 'tools_enabled': settings.tools_enabled, 'auto_apply': bool(settings.downloads_auto_apply)}
    return ZUSTAND

def state() -> dict:
    auto_wache_starten()
    return _read_state()

def start_tool(wid: str) -> dict:
    if ZUSTAND['running']:
        return {'text': texts.sag('fehler.werkzeug_laeuft_nicht'), 'actions': [], 'data': {}, 'fehler': True}
    for w in core.find_tools():
        if w.id != wid:
            continue
        ok, grund = w.check()
        if not ok:
            return {'text': grund, 'actions': [], 'data': {}, 'fehler': True}
        ZUSTAND['running'] = wid
        try:
            result = w.starte()
        finally:
            ZUSTAND['running'] = None
        ZUSTAND['result'] = result
        return result
    return {'text': f'Unbekanntes Tool: {wid}', 'actions': [], 'data': {}, 'fehler': True}

def toggle_tool(wid: str, an: bool) -> dict:
    e = Settings.laden()
    e.toggle_tool(wid, an)
    e.speichern()
    return _read_state()

def set_language(language: str) -> dict:
    e = Settings.laden()
    e.language = language
    e.speichern()
    texts.set_language(language)
    return _read_state()

def set_downloads_folder(path: str) -> dict:
    e = Settings.laden()
    e.downloads_folder = path
    e.speichern()
    return _read_state()

def choose_folder(auswahl: bool = False) -> str:
    import webview

    fenster = _window()
    if fenster is None:
        return ''

    try:
        gewaehlt = fenster.create_file_dialog(webview.FileDialog.FOLDER)
    except Exception:
        return ''

    path = (gewaehlt[0] if gewaehlt else '') or ''
    if path and not auswahl:
        set_downloads_folder(path)
    return path


def choose_tool_folder() -> str:
    import webview

    fenster = _window()
    if fenster is None:
        return ''

    try:
        gewaehlt = fenster.create_file_dialog(webview.FileDialog.FOLDER)
    except Exception:
        return ''

    return (gewaehlt[0] if gewaehlt else '') or ''


def settings_lesen() -> dict:
    e = Settings.laden()

    ordner = set()
    mitgeliefert = []
    for w in core.find_tools():
        ordner.update(_ordner_von_tool(w))
        mitgeliefert.append({"id": w.id, "name": w.name, "pfad": w.folder,
                             "beta": w.beta,
                             "an": e.tool_is_enabled(w.id)})

    regeln = []
    for r in e.sortier_regeln:
        if isinstance(r, dict) and r.get("wert"):
            regeln.append({"art": r.get("art", "endung"),
                           "wert": r.get("wert", ""),
                           "ziel": r.get("ziel", "")})

    return {
        "language": e.language,
        "downloads_folder": e.downloads_folder,
        "downloads_min_age": e.downloads_min_age,
        "downloads_interval": e.downloads_interval,
        "downloads_on_new_files": bool(e.downloads_on_new_files),
        "auto_apply": bool(e.downloads_auto_apply),
        "regeln": regeln,
        "ordner": sorted(ordner),
        "tools_mitgeliefert": mitgeliefert,
        "eigene_werkzeuge": [dict(w) for w in e.eigene_werkzeuge
                             if isinstance(w, dict)],
        "texte": settings_texts(e.language),
    }


def _ordner_von_tool(w) -> list:
    ordner = []
    try:
        kategorien = getattr(w.modul, "categories", None)
        if callable(kategorien):
            for k in kategorien():
                name = getattr(k, "name", None) or getattr(k, "folder", None)
                if name:
                    ordner.append(str(name))
    except Exception:
        pass
    return ordner


def settings_texts(sprache: str) -> dict:
    texts.set_language(sprache)
    return {k: texts.sag(k) for k in texts.all_keys()
            if k.startswith("einstellungen.")}


def settings_sprache_setzen(sprache: str) -> dict:
    e = Settings.laden()
    e.language = sprache if sprache in ("de", "en") else "de"
    e.speichern()
    texts.set_language(e.language)
    return _read_state()


def settings_downloads_setzen(pfad: str) -> dict:
    e = Settings.laden()
    pfad = str(pfad or "").strip()
    if pfad and not os.path.isdir(pfad):
        return {"ok": False, "fehler": "ORDNER FEHLT"}
    e.downloads_folder = pfad or _standard_downloads()
    e.speichern()
    return {"ok": True, "downloads_folder": e.downloads_folder}


def settings_min_age_setzen(sekunden: int) -> dict:
    e = Settings.laden()
    try:
        sek = int(sekunden)
    except (TypeError, ValueError):
        sek = 30
    e.downloads_min_age = max(0, sek)
    e.speichern()
    return {"ok": True, "downloads_min_age": e.downloads_min_age}


def settings_regel_hinzufuegen(art: str, wert: str, ziel: str) -> dict:
    e = Settings.laden()
    regel = e.regel_hinzufuegen(art, wert, ziel)
    if regel is None:
        return {"ok": False, "fehler": "UNGUELTIG"}
    e.speichern()
    return {"ok": True, "regel": regel, "regeln": e.sortier_regeln}


def settings_regel_entfernen(art: str, wert: str) -> dict:
    e = Settings.laden()
    weg = e.regel_entfernen(art, wert)
    e.speichern()
    return {"ok": weg, "regeln": e.sortier_regeln}


def settings_werkzeug_hinzufuegen(pfad: str) -> dict:
    e = Settings.laden()
    meldung = e.werkzeug_hinzufuegen(pfad)
    if meldung != "OK":
        return {"ok": False, "fehler": meldung}
    e.speichern()
    core.reload_tools()
    return {"ok": True, "eigene_werkzeuge": e.eigene_werkzeuge,
            "tools": _read_state()["tools"]}


def settings_werkzeug_entfernen(pfad: str) -> dict:
    e = Settings.laden()
    weg = e.werkzeug_entfernen(pfad)
    e.speichern()
    core.reload_tools()
    return {"ok": weg, "eigene_werkzeuge": e.eigene_werkzeuge,
            "tools": _read_state()["tools"]}

def refresh() -> None:
    fenster = _window()
    if fenster is None:
        return
    try:
        fenster.evaluate_js('scrinium.state(' + json.dumps(_read_state()).replace('</', '<\\/') + ')')
    except Exception:
        pass

def preview(wid: str) -> dict:
    for w in core.find_tools():
        if w.id != wid:
            continue
        vorschau_fn = getattr(w.modul, 'preview', None)
        if not callable(vorschau_fn):
            return {'dateien': [], 'geprueft': 0}
        try:
            roh = vorschau_fn()
        except Exception as exc:
            return {'dateien': [], 'geprueft': 0, 'fehler': str(exc)}
        if not isinstance(roh, dict):
            return {'dateien': [], 'geprueft': 0}
        dateien = []
        for d in roh.get('dateien', [])[:200]:
            if not isinstance(d, dict):
                continue
            dateien.append({'name': str(d.get('name', '')), 'ziel': d.get('ziel') or '', 'grund': d.get('grund') or '', 'size': d.get('size', 0)})
        return {'dateien': dateien, 'geprueft': int(roh.get('geprueft', len(dateien))), 'moved': int(roh.get('moved', 0)), 'skipped': int(roh.get('skipped', 0))}
    return {'dateien': [], 'geprueft': 0}

def action(wid: str, kennung: str) -> dict:
    for w in core.find_tools():
        if wid and w.id != wid:
            continue
        ausfuehren = getattr(w.modul, 'run_action', None)
        if not callable(ausfuehren):
            continue
        try:
            result = ausfuehren(kennung)
        except Exception as exc:
            return {'text': str(exc), 'actions': [], 'data': {}, 'fehler': True}
        if isinstance(result, dict):
            return result
    return {'text': texts.sag('fehler.aktion_unbekannt'), 'actions': [],
            'data': {}, 'fehler': True}

def open_folder() -> str:
    import subprocess

    e = Settings.laden()
    folder = e.downloads_folder
    if folder and os.path.isdir(folder):
        try:
            if os.name == "nt":
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
            return folder
        except OSError:
            pass
    return ''

def open_settings() -> str:
    import webview

    from .window import _hintergrundfarbe, bridge_api, runde_fenster_spaeter

    titel = texts.sag("einstellungen.titel") or "Einstellungen"

    html = _settings_html()
    if not html:
        print("Scrinium: settings.html nicht gefunden - "
              "Einstellungen nicht verfuegbar.")
        return ""
    if _window() is None:
        print("Scrinium: kein Hauptfenster - Einstellungen nicht moeglich.")
        return ""

    try:
        webview.create_window(
            titel, html, js_api=bridge_api(),
            width=900, height=820, min_size=(700, 600),
            background_color=_hintergrundfarbe())
        runde_fenster_spaeter()
    except Exception as e:
        print(f"Scrinium: Einstellungen konnten nicht oeffnen ({e}).")
        return ""
    return "offen"


def _settings_html() -> str:
    hier = os.path.dirname(os.path.abspath(__file__))
    pfad = os.path.join(hier, "settings.html")
    if os.path.isfile(pfad):
        return pfad
    if getattr(sys, "frozen", False):
        gepackt = os.path.join(os.path.dirname(sys.executable),
                               "scrinium", "settings.html")
        if os.path.isfile(gepackt):
            return gepackt
    return ""


# --- automatic sorting (watcher) ---------------------------------------
#
# The watcher is secured twice on purpose: `downloads_on_new_files` turns
# watching on, `downloads_auto_apply` turns moving on. Without the second
# flag the app would move files before the user ever confirmed the preview
# rule - that is why `auto_apply` is off.

_AUTO: dict = {'thread': None, 'snap': None, 'laeuft': False}

# These extensions are half loaded files; they must never count as done,
# even when a downloader already set the timestamps.
TEIL_ENDUNGEN = ('.crdownload', '.part', '.partial', '.download', '.opdownload',
                 '.tmp', '.temp', '.filepart')


def _halb_geladen(name: str) -> bool:
    return name.lower().endswith(TEIL_ENDUNGEN)


def reife_dateien(jetzt_snap, alt_snap, min_age: float, jetzt_ts: float) -> list:
    """Names that are new since the last look and have settled long enough.

    Without a first look there is nothing to do: at start the app only
    remembers what is already there, so a fresh Scrinium does not walk the
    whole downloads folder.
    """
    if alt_snap is None:
        return []
    neu = jetzt_snap.names - alt_snap.names
    reif = []
    for name in neu:
        if _halb_geladen(name):
            continue
        info = jetzt_snap.sizes.get(name)
        if not info:
            continue
        if jetzt_ts - info[1] >= min_age:
            reif.append(name)
    return sorted(reif)


def _sortierer():
    for w in core.find_tools():
        if os.path.basename(w.folder).lstrip('_') == 'downloadsorter':
            return w
    return None


def _auto_schleife() -> None:
    from .watcher import Snapshot

    while True:
        try:
            e = Settings.laden()
            w = _sortierer()
            ordner = e.downloads_folder
            aktiv = (bool(e.downloads_on_new_files) and bool(e.downloads_auto_apply)
                     and w is not None and e.tool_is_enabled(w.id)
                     and bool(ordner) and os.path.isdir(ordner))
            if not aktiv:
                _AUTO['snap'] = None
                time.sleep(5.0)
                continue

            jetzt_snap = Snapshot().take(ordner)
            reif = reife_dateien(jetzt_snap, _AUTO['snap'],
                                 max(1, int(e.downloads_min_age)), time.time())
            _AUTO['snap'] = jetzt_snap

            if reif and not _AUTO['laeuft'] and ZUSTAND['running'] is None:
                _AUTO['laeuft'] = True
                try:
                    start_tool(w.id)
                    _AUTO['snap'] = Snapshot().take(ordner)
                    refresh()
                finally:
                    _AUTO['laeuft'] = False
        except Exception:
            pass
        time.sleep(3.0)


def auto_wache_starten() -> None:
    if _AUTO['thread'] is not None:
        return
    t = threading.Thread(target=_auto_schleife, name='scrinium-auto', daemon=True)
    _AUTO['thread'] = t
    t.start()


def settings_auto_setzen(an: bool) -> dict:
    e = Settings.laden()
    e.downloads_auto_apply = bool(an)
    e.speichern()
    if not e.downloads_auto_apply:
        _AUTO['snap'] = None
    return {'ok': True, 'auto_apply': e.downloads_auto_apply}


# --- install .tool packages --------------------------------------------

def choose_tool_package() -> str:
    """Opens the file dialog and returns the chosen path.

    The dialog is called here on the api thread, not on the main loop:
    pywebview moves it there itself via idle_add and waits on a semaphore.
    Calling it from the main loop made that loop wait for itself and the
    app froze.
    """
    import logging

    import webview

    alle = list(webview.windows)
    fenster = alle[-1] if alle else _window()
    logging.info('dialog: %s Fenster, nutze %r', len(alle), getattr(fenster, 'title', None))
    if fenster is None:
        return ''

    try:
        gewaehlt = fenster.create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=False,
            file_types=('Werkzeugpakete (*.tool;*.tol)', 'Alle Dateien (*.*)'))
    except Exception:
        logging.exception('dialog: Auswahl fehlgeschlagen')
        return ''
    logging.info('dialog: Ergebnis %r', gewaehlt)

    if not gewaehlt:
        return ''
    if isinstance(gewaehlt, (list, tuple)):
        return gewaehlt[0] if gewaehlt else ''
    return str(gewaehlt)


def werkzeug_paket_installieren(pfad: str) -> dict:
    from . import paket
    from .settings import config_dir

    ziel_basis = os.path.join(config_dir(), 'tools')
    ergebnis = paket.installieren(pfad, ziel_basis)
    if not ergebnis.get('ok'):
        return ergebnis

    e = Settings.laden()
    meldung = e.werkzeug_hinzufuegen(ergebnis['pfad'])
    if meldung not in ('OK', 'SCHON DABEI'):
        return {'ok': False, 'meldung': meldung, 'pfad': ergebnis['pfad']}
    e.speichern()
    core.reload_tools()
    ergebnis['tools'] = _read_state()['tools']
    return ergebnis


def catalog_read() -> dict:
    from . import katalog

    ok, message, rows = katalog.load()
    return {'ok': ok, 'meldung': message, 'entries': _mark_installed(rows)}


def _mark_installed(rows: list[dict]) -> list[dict]:
    present = {tool.get('id') for tool in _read_state()['tools']}
    for row in rows:
        row['installed'] = row['id'] in present
    return rows


def catalog_install(ident: str) -> dict:
    import shutil
    import tempfile

    from . import katalog

    ok, message, rows = katalog.load()
    if not ok:
        return {'ok': False, 'meldung': message, 'entries': []}

    entry = next((row for row in rows if row['id'] == ident), None)
    if entry is None:
        return {'ok': False, 'meldung': 'UNBEKANNT', 'entries': rows}

    folder = tempfile.mkdtemp(prefix='scrinium_catalog_')
    path = os.path.join(folder, entry['asset'])
    try:
        ok, message = katalog.download(entry, path)
        if not ok:
            return {'ok': False, 'meldung': message, 'entries': rows}
        result = werkzeug_paket_installieren(path)
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    result['entries'] = _mark_installed(rows)
    return result


def fenster_schliessen() -> str:
    """Closes the settings window - JS `window.close()` does not do it."""
    try:
        import webview
    except Exception:
        return ''
    fenster = _FENSTER
    offene = [w for w in getattr(webview, 'windows', []) if w is not fenster]
    if not offene:
        return ''
    try:
        offene[-1].destroy()
    except Exception:
        return ''
    return 'zu'
