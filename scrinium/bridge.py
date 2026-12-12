from __future__ import annotations

import json
import os
import sys
import threading
import time

from . import core, texts
from .settings import Settings, _default_downloads

STATE = {'tools': [], 'settings': {}, 'running': None, 'result': None}
_WINDOW = None
_AUTO: dict = {'thread': None, 'snap': None, 'running': False}
PARTIAL_EXT = ('.crdownload', '.part', '.partial', '.download', '.opdownload',
               '.tmp', '.temp', '.filepart')


def _window():
    return _WINDOW


def set_window(window_obj) -> None:
    global _WINDOW
    _WINDOW = window_obj


def _manifest(folder) -> dict:
    try:
        with open(os.path.join(folder, 'tool.json'), encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: str(data[k]) for k in ('version', 'autor', 'author', 'sha256')
            if data.get(k)}


def _read_state() -> dict:
    cfg = Settings.load()
    texts.set_language(cfg.language)
    found = core.find_tools()
    own = {os.path.normcase(os.path.abspath(e.get('path', '')))
           for e in cfg.own_tools if isinstance(e, dict)}
    STATE['tools'] = [dict(_manifest(w.folder),
                           id=w.id, name=w.name, beta=w.beta, error=w.error,
                           on=cfg.tool_is_enabled(w.id),
                           own=os.path.normcase(os.path.abspath(w.folder)) in own,
                           ready=w.check()[0], reason=w.check()[1])
                      for w in found]
    STATE['settings'] = {'language': cfg.language,
                         'downloads_folder': cfg.downloads_folder,
                         'tools_enabled': cfg.tools_enabled,
                         'auto_apply': bool(cfg.downloads_auto_apply)}
    return STATE


def state() -> dict:
    start_watch()
    return _read_state()


def _pack(res) -> dict:
    """Normalises a tool result into the keys the UI reads."""
    out = {'text': '', 'actions': [], 'data': {}, 'error': False}
    if isinstance(res, dict):
        out['text'] = str(res.get('text') or '')
        out['actions'] = res.get('actions') or []
        out['data'] = res.get('data') or {}
        out['error'] = bool(res.get('error', res.get('fehler', False)))
    elif res is not None:
        out['text'] = str(res)
    return out


def start_tool(wid: str) -> dict:
    if STATE['running']:
        return {'text': texts.say('error.tool_not_running'),
                'actions': [], 'data': {}, 'error': True}
    for w in core.find_tools():
        if w.id != wid:
            continue
        ok, reason = w.check()
        if not ok:
            return {'text': reason, 'actions': [], 'data': {}, 'error': True}
        STATE['running'] = wid
        try:
            result = _pack(w.start())
        finally:
            STATE['running'] = None
        STATE['result'] = result
        return result
    return {'text': f'Unbekanntes Tool: {wid}', 'actions': [], 'data': {},
            'error': True}


def toggle_tool(wid: str, on: bool) -> dict:
    cfg = Settings.load()
    cfg.toggle_tool(wid, on)
    cfg.save()
    return _read_state()


def set_language(language: str) -> dict:
    cfg = Settings.load()
    cfg.language = language
    cfg.save()
    texts.set_language(language)
    return _read_state()


def set_downloads_folder(path: str) -> dict:
    cfg = Settings.load()
    cfg.downloads_folder = path
    cfg.save()
    return _read_state()


def _pick_folder(win) -> str:
    import webview

    try:
        chosen = win.create_file_dialog(webview.FileDialog.FOLDER)
    except Exception:
        return ''
    return (chosen[0] if chosen else '') or ''


def choose_folder(pick_only: bool = False) -> str:
    win = _window()
    if win is None:
        return ''
    path = _pick_folder(win)
    if path and not pick_only:
        set_downloads_folder(path)
    return path


def choose_tool_folder() -> str:
    win = _window()
    if win is None:
        return ''
    return _pick_folder(win)


def _tool_folders(w) -> list:
    folders = []
    try:
        cats = getattr(w.module, 'categories', None)
        if callable(cats):
            for k in cats():
                name = getattr(k, 'name', None) or getattr(k, 'folder', None)
                if name:
                    folders.append(str(name))
    except Exception:
        pass
    return folders


def settings_texts(lang: str) -> dict:
    texts.set_language(lang)
    return {k: texts.say(k) for k in texts.all_keys()
            if k.startswith('settings.')}


def settings_read() -> dict:
    cfg = Settings.load()

    folders = set()
    bundled = []
    for w in core.find_tools():
        folders.update(_tool_folders(w))
        bundled.append({'id': w.id, 'name': w.name, 'path': w.folder,
                        'beta': w.beta, 'on': cfg.tool_is_enabled(w.id)})

    rules = []
    for r in cfg.rules:
        if isinstance(r, dict) and r.get('value'):
            rules.append({'kind': r.get('kind', 'ext'),
                          'value': r.get('value', ''),
                          'target': r.get('target', '')})

    return {
        'language': cfg.language,
        'downloads_folder': cfg.downloads_folder,
        'downloads_min_age': cfg.downloads_min_age,
        'downloads_interval': cfg.downloads_interval,
        'downloads_on_new_files': bool(cfg.downloads_on_new_files),
        'auto_apply': bool(cfg.downloads_auto_apply),
        'rules': rules,
        'folders': sorted(folders),
        'bundled_tools': bundled,
        'own_tools': [dict(w) for w in cfg.own_tools
                      if isinstance(w, dict)],
        'texts': settings_texts(cfg.language),
    }


def settings_set_language(lang: str) -> dict:
    cfg = Settings.load()
    cfg.language = lang if lang in ('de', 'en') else 'de'
    cfg.save()
    texts.set_language(cfg.language)
    return _read_state()


def settings_set_folder(path: str) -> dict:
    cfg = Settings.load()
    path = str(path or '').strip()
    if path and not os.path.isdir(path):
        return {'ok': False, 'error': 'ORDNER FEHLT'}
    cfg.downloads_folder = path or _default_downloads()
    cfg.save()
    return {'ok': True, 'downloads_folder': cfg.downloads_folder}


def settings_set_min_age(seconds: int) -> dict:
    cfg = Settings.load()
    try:
        secs = int(seconds)
    except (TypeError, ValueError):
        secs = 30
    cfg.downloads_min_age = max(0, secs)
    cfg.save()
    return {'ok': True, 'downloads_min_age': cfg.downloads_min_age}


def settings_rule_add(kind: str, value: str, target: str) -> dict:
    cfg = Settings.load()
    rule = cfg.rule_add(kind, value, target)
    if rule is None:
        return {'ok': False, 'error': 'UNGUELTIG'}
    cfg.save()
    return {'ok': True, 'rule': rule, 'rules': cfg.rules}


def settings_rule_remove(kind: str, value: str) -> dict:
    cfg = Settings.load()
    removed = cfg.rule_remove(kind, value)
    cfg.save()
    return {'ok': removed, 'rules': cfg.rules}


def settings_tool_add(path: str) -> dict:
    cfg = Settings.load()
    message = cfg.tool_add(path)
    if message != 'OK':
        return {'ok': False, 'error': message}
    cfg.save()
    core.reload_tools()
    return {'ok': True, 'own_tools': cfg.own_tools,
            'tools': _read_state()['tools']}


def settings_tool_remove(path: str) -> dict:
    cfg = Settings.load()
    removed = cfg.tool_remove(path)
    cfg.save()
    core.reload_tools()
    return {'ok': removed, 'own_tools': cfg.own_tools,
            'tools': _read_state()['tools']}


def remove_tool(wid: str) -> dict:
    import shutil

    from .settings import config_dir

    cfg = Settings.load()
    target = None
    for w in core.find_tools():
        if w.id == wid:
            target = os.path.abspath(w.folder)
            break
    if target is None:
        return {'ok': False, 'tools': _read_state()['tools']}

    removed = cfg.tool_remove(target)
    cfg.tools_enabled.pop(wid, None)
    cfg.save()

    install_root = os.path.abspath(os.path.join(config_dir(), 'tools'))
    if removed and os.path.dirname(target) == install_root:
        shutil.rmtree(target, ignore_errors=True)

    core.reload_tools()
    return {'ok': removed, 'tools': _read_state()['tools']}


def refresh() -> None:
    win = _window()
    if win is None:
        return
    try:
        win.evaluate_js('scrinium.state(' +
                        json.dumps(_read_state()).replace('</', '<\\/') + ')')
    except Exception:
        pass


def preview(wid: str) -> dict:
    for w in core.find_tools():
        if w.id != wid:
            continue
        preview_fn = getattr(w.module, 'preview', None)
        if not callable(preview_fn):
            return {'files': [], 'checked': 0}
        try:
            raw = preview_fn()
        except Exception as exc:
            return {'files': [], 'checked': 0, 'error': str(exc)}
        if not isinstance(raw, dict):
            return {'files': [], 'checked': 0}
        files = []
        for d in (raw.get('files') or raw.get('dateien') or [])[:200]:
            if not isinstance(d, dict):
                continue
            files.append({'name': str(d.get('name', '')),
                          'target': d.get('target') or d.get('ziel') or '',
                          'reason': d.get('reason') or d.get('grund') or '',
                          'size': d.get('size', 0)})
        return {'files': files,
                'checked': int(raw.get('checked', raw.get('geprueft', len(files)))),
                'moved': int(raw.get('moved', 0)),
                'skipped': int(raw.get('skipped', 0))}
    return {'files': [], 'checked': 0}


def action(wid: str, key: str) -> dict:
    for w in core.find_tools():
        if wid and w.id != wid:
            continue
        runner = getattr(w.module, 'run_action', None)
        if not callable(runner):
            continue
        try:
            result = runner(key)
        except Exception as exc:
            return {'text': str(exc), 'actions': [], 'data': {}, 'error': True}
        if isinstance(result, dict):
            return _pack(result)
    return {'text': texts.say('error.unknown_action'), 'actions': [],
            'data': {}, 'error': True}


def open_folder() -> str:
    import subprocess

    cfg = Settings.load()
    folder = cfg.downloads_folder
    if folder and os.path.isdir(folder):
        try:
            if os.name == 'nt':
                os.startfile(folder)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', folder])
            else:
                subprocess.Popen(['xdg-open', folder])
            return folder
        except OSError:
            pass
    return ''


def open_settings() -> str:
    import webview

    from .window import _bg_color, bridge_api, round_later

    title = texts.say('settings.title') or 'Einstellungen'

    html = _settings_html()
    if not html:
        print('Scrinium: settings.html nicht gefunden - '
              'Einstellungen nicht verfuegbar.')
        return ''
    if _window() is None:
        print('Scrinium: kein Hauptfenster - Einstellungen nicht moeglich.')
        return ''

    try:
        webview.create_window(
            title, html, js_api=bridge_api(),
            width=900, height=820, min_size=(700, 600),
            background_color=_bg_color())
        round_later()
    except Exception as e:
        print(f'Scrinium: Einstellungen konnten nicht oeffnen ({e}).')
        return ''
    return 'open'


def _settings_html() -> str:
    base = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, 'settings.html')
    if os.path.isfile(path):
        return path
    if getattr(sys, 'frozen', False):
        packed = os.path.join(os.path.dirname(sys.executable),
                              'scrinium', 'settings.html')
        if os.path.isfile(packed):
            return packed
    return ''


def _partial(name: str) -> bool:
    return name.lower().endswith(PARTIAL_EXT)


def ready_files(new_snap, old_snap, min_age: float, now: float) -> list:
    """Names that are new since the last look and have settled long enough."""
    if old_snap is None:
        return []
    fresh = new_snap.names - old_snap.names
    ready = []
    for name in fresh:
        if _partial(name):
            continue
        info = new_snap.sizes.get(name)
        if not info:
            continue
        if now - info[1] >= min_age:
            ready.append(name)
    return sorted(ready)


def _sorter():
    for w in core.find_tools():
        if os.path.basename(w.folder).lstrip('_') == 'downloadsorter':
            return w
    return None


def _auto_loop() -> None:
    from .watcher import Snapshot

    while True:
        try:
            cfg = Settings.load()
            w = _sorter()
            folder = cfg.downloads_folder
            active = (bool(cfg.downloads_on_new_files)
                      and bool(cfg.downloads_auto_apply)
                      and w is not None and cfg.tool_is_enabled(w.id)
                      and bool(folder) and os.path.isdir(folder))
            if not active:
                _AUTO['snap'] = None
                time.sleep(5.0)
                continue

            snap = Snapshot().take(folder)
            ready = ready_files(snap, _AUTO['snap'],
                                max(1, int(cfg.downloads_min_age)), time.time())
            _AUTO['snap'] = snap

            if ready and not _AUTO['running'] and STATE['running'] is None:
                _AUTO['running'] = True
                try:
                    start_tool(w.id)
                    _AUTO['snap'] = Snapshot().take(folder)
                    refresh()
                finally:
                    _AUTO['running'] = False
        except Exception:
            pass
        time.sleep(3.0)


def start_watch() -> None:
    if _AUTO['thread'] is not None:
        return
    t = threading.Thread(target=_auto_loop, name='scrinium-auto', daemon=True)
    _AUTO['thread'] = t
    t.start()


def settings_set_auto(on: bool) -> dict:
    cfg = Settings.load()
    cfg.downloads_auto_apply = bool(on)
    cfg.save()
    if not cfg.downloads_auto_apply:
        _AUTO['snap'] = None
    return {'ok': True, 'auto_apply': cfg.downloads_auto_apply}


def choose_tool_package() -> str:
    """Opens the file dialog and returns the chosen path."""
    import logging

    import webview

    wins = list(webview.windows)
    win = wins[-1] if wins else _window()
    logging.info('dialog: %s Fenster, nutze %r', len(wins),
                 getattr(win, 'title', None))
    if win is None:
        return ''

    try:
        chosen = win.create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=False,
            file_types=('Werkzeugpakete (*.tool;*.tol)', 'Alle Dateien (*.*)'))
    except Exception:
        logging.exception('dialog: Auswahl fehlgeschlagen')
        return ''
    logging.info('dialog: Ergebnis %r', chosen)

    if not chosen:
        return ''
    if isinstance(chosen, (list, tuple)):
        return chosen[0] if chosen else ''
    return str(chosen)


def install_tool_package(path: str) -> dict:
    from . import package
    from .settings import config_dir

    base = os.path.join(config_dir(), 'tools')
    result = package.install(path, base)
    if not result.get('ok'):
        return _pkg(result)

    cfg = Settings.load()
    where = result.get('path') or result.get('pfad') or ''
    message = cfg.tool_add(where)
    if message not in ('ok', 'already_installed'):
        return {'ok': False, 'message': message, 'path': where}
    cfg.save()
    core.reload_tools()
    out = _pkg(result)
    out['tools'] = _read_state()['tools']
    return out


def _pkg(result: dict) -> dict:
    out = dict(result)
    if 'meldung' in out:
        out['message'] = out.pop('meldung')
    if 'pfad' in out:
        out['path'] = out.pop('pfad')
    if 'fehler' in out:
        out['error'] = out.pop('fehler')
    return out


def catalog_read() -> dict:
    from . import catalog

    ok, message, rows = catalog.load()
    return {'ok': ok, 'message': message, 'entries': _mark_installed(rows)}


def _mark_installed(rows: list[dict]) -> list[dict]:
    present = {tool.get('id') for tool in _read_state()['tools']}
    for row in rows:
        row['installed'] = row['id'] in present
    return rows


def catalog_install(ident: str) -> dict:
    import shutil
    import tempfile

    from . import catalog

    ok, message, rows = catalog.load()
    if not ok:
        return {'ok': False, 'message': message, 'entries': []}

    entry = next((row for row in rows if row['id'] == ident), None)
    if entry is None:
        return {'ok': False, 'message': 'UNBEKANNT', 'entries': rows}

    folder = tempfile.mkdtemp(prefix='scrinium_catalog_')
    path = os.path.join(folder, entry['asset'])
    try:
        ok, message = catalog.download(entry, path)
        if not ok:
            return {'ok': False, 'message': message, 'entries': rows}
        result = install_tool_package(path)
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    result['entries'] = _mark_installed(rows)
    return result


def close_settings_window() -> str:
    """Closes the settings window - JS `window.close()` does not do it."""
    try:
        import webview
    except Exception:
        return ''
    win = _WINDOW
    others = [w for w in getattr(webview, 'windows', []) if w is not win]
    if not others:
        return ''
    try:
        others[-1].destroy()
    except Exception:
        return ''
    return 'closed'
