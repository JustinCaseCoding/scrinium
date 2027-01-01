"""Window binding: what the browser calls, handed to :mod:`scrinium.services`.

Every decision - starting a tool, installing, removing, switching on and
off, upgrading - lives in ``services.py``; this module only adds what
belongs to the open window: reading the picker's drives, choosing files
in a dialog, refreshing the page and opening the settings window.
"""

from __future__ import annotations

import ctypes
import json
import logging
import os
import sys

from . import core, services, texts
from . import tool_ui as ui_contract

LOG = logging.getLogger(__name__)

_WINDOW = None
_SETTINGS_WINDOW = None


def get_window():
    return _WINDOW


def set_window(window_obj) -> None:
    global _WINDOW
    _WINDOW = window_obj


def state() -> dict:
    return services.read_state()


def ui_texts(lang: str) -> dict:
    return services.ui_texts(lang)


def _pack(res) -> dict:
    return services.pack(res)


def _manifest(folder) -> dict:
    return services.manifest(folder)


def _find_tool(wid: str):
    return services.tool_of(wid)


def _is_enabled(tool) -> bool:
    return core.enabled(tool)


def _find_enabled(wid: str):
    """A tool the window may call; a switched-off one is listed, never loaded."""
    for w in core.find_tools():
        if w.id == wid:
            return w
    return None


def _find_listed(wid: str):
    """Any tool by id, a switched-off one included, but not imported."""
    for w in core.find_tools():
        if w.id != wid and core.tool_id(w.folder) != wid:
            continue
        if core.enabled(w):
            return w
        return core.Tool(folder=w.folder, name=w.name, ident=w.id,
                         beta=w.beta)
    return None


def tool_ui(wid: str) -> dict:
    """Read the normalized ui tree of a tool, or the fallback signal."""
    tool = _find_listed(wid)
    if tool is None:
        return {'ok': False, 'ui': None,
                'error': texts.say('error.unknown_tool', id=wid), 'trace': ''}
    if not _is_enabled(tool):
        return {'ok': False, 'ui': None,
                'error': texts.say('error.tool_off'), 'trace': ''}
    return ui_contract.read(tool)


def tool_ui_event(wid: str, key: str, values=None) -> dict:
    """Call one ui event of a tool and return the normalized result."""
    tool = _find_enabled(wid)
    if tool is None:
        return {'ok': False, 'text': '', 'ui': None, 'updates': {},
                'error': texts.say('error.unknown_tool', id=wid), 'trace': ''}
    if not _is_enabled(tool):
        return {'ok': False, 'text': '', 'ui': None, 'updates': {},
                'error': texts.say('error.tool_off'), 'trace': ''}
    result = ui_contract.event(tool, str(key or ''), values)
    if result.get('reload'):
        tree = ui_contract.read(tool)
        if not tree.get('ok'):
            result['ok'] = False
            result['ui'] = None
            result['error'] = tree.get('error') or result.get('error')
            if tree.get('trace'):
                result['trace'] = tree['trace']
        elif tree.get('ui') is not None or not result.get('ui'):
            result['ui'] = tree.get('ui')
        result.pop('reload', None)
    return result


def start_tool(wid: str) -> dict:
    result = services.start(wid)
    refresh()
    return result


def cancel_tool() -> dict:
    """Asks the running tool to stop at its next step; it decides."""
    return {"cancelling": services.request_cancel()}


def toggle_tool(wid: str, on: bool) -> dict:
    state = services.toggle(wid, on)
    refresh()
    return state


def set_language(language: str) -> dict:
    state = services.set_language(language)
    refresh()
    return state


def preview(wid: str) -> dict:
    return services.preview(wid)


def action(wid: str, key: str) -> dict:
    return services.action(wid, key)


def settings_read() -> dict:
    return services.settings_read()


def settings_set_language(lang: str) -> dict:
    state = services.set_language(lang if lang in ('de', 'en') else 'en')
    refresh()
    return state


def settings_set_gui(gui: str) -> dict:
    state = services.set_gui(gui)
    refresh()
    return state


def settings_set_theme(theme: str) -> dict:
    state = services.set_theme(theme)
    refresh()
    return state


def settings_set_accent(accent: str) -> dict:
    state = services.set_accent(accent)
    refresh()
    return state


def update_check(force: bool = True) -> dict:
    return services.update_check(force)


def update_install() -> dict:
    return services.update_install()


def settings_tool_add(path: str) -> dict:
    result = services.add_folder(path)
    if result.get('ok'):
        refresh()
    return result


def settings_tool_remove(path: str) -> dict:
    result = services.remove_by_path(path)
    refresh()
    return result


def remove_tool(wid: str) -> dict:
    result = services.remove(wid)
    refresh()
    return result


def refresh() -> None:
    win = get_window()
    if win is None:
        return
    try:
        win.evaluate_js('scrinium.state(' +
                        json.dumps(services.read_state()).replace('</', '<\\/') + ')')
    except Exception:
        LOG.exception('refresh: the window did not take the state')


def _pick_folder(win) -> str:
    import webview

    try:
        chosen = win.create_file_dialog(webview.FileDialog.FOLDER)
    except Exception:
        LOG.exception('dialog: folder choice failed')
        return ''
    return (chosen[0] if chosen else '') or ''


def choose_tool_folder() -> str:
    win = get_window()
    if win is None:
        return ''
    return _pick_folder(win)


def open_settings() -> str:
    import webview

    from .window import _bg_color, bridge_api, round_later, transparent_needed

    global _SETTINGS_WINDOW

    title = texts.say('settings.title')

    html = _settings_html()
    if not html:
        print(texts.say("bridge.no_settings"))
        return ''
    if get_window() is None:
        print(texts.say("bridge.no_window"))
        return ''

    existing = _SETTINGS_WINDOW
    if existing is not None and existing in list(getattr(webview, 'windows', [])):
        try:
            existing.restore()
        except Exception:
            LOG.exception('settings: restore failed')
        try:
            existing.show()
        except Exception:
            LOG.exception('settings: show failed')
        return 'open'

    try:
        _SETTINGS_WINDOW = webview.create_window(
            title, html, js_api=bridge_api(),
            width=900, height=820, min_size=(700, 600),
            background_color=_bg_color(), transparent=transparent_needed())
        round_later()
    except Exception as e:
        print(texts.say("bridge.settings_error", err=e))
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


def _windows_drives() -> list:
    """Every drive letter Windows reports, each as the root the picker opens."""
    try:
        mask = ctypes.windll.kernel32.GetLogicalDrives()
    except Exception:
        LOG.exception('drive list: GetLogicalDrives failed')
        mask = 0
    drives = []
    for bit in range(26):
        if not mask & (1 << bit):
            continue
        root = f"{chr(ord('A') + bit)}:\\"
        ready = False
        try:
            ready = bool(ctypes.windll.kernel32.GetDriveTypeW(root))
        except Exception:
            LOG.exception('drive list: type of %s unknown, keeping it', root)
            ready = True
        if ready:
            drives.append(root)
    return drives


def browse(path: str = '') -> dict:
    """Lists a folder for the picker inside the window. Files are .tool only."""
    start = os.path.expanduser(path or '~')
    folder = os.path.abspath(start)
    if not os.path.isdir(folder):
        folder = os.path.expanduser('~')

    drives = _windows_drives() if os.name == 'nt' else []

    entries = []
    try:
        with os.scandir(folder) as scan:
            for item in scan:
                if item.name.startswith('.'):
                    continue
                if item.is_dir():
                    entries.append({'name': item.name, 'dir': True,
                                    'path': item.path, 'size': 0})
                elif item.name.lower().endswith('.tool'):
                    try:
                        size = item.stat().st_size
                    except OSError:
                        size = 0
                    entries.append({'name': item.name, 'dir': False,
                                    'path': item.path, 'size': size})
    except OSError:
        return {'ok': False, 'message': texts.say('picker.unreadable'),
                'path': folder, 'entries': [], 'parent': '',
                'drives': drives}

    entries.sort(key=lambda row: (not row['dir'], str(row['name']).lower()))
    parent = os.path.dirname(folder)
    return {'ok': True, 'path': folder,
            'parent': parent if parent != folder else '',
            'home': os.path.expanduser('~'), 'entries': entries,
            'drives': drives}


def choose_tool_package() -> str:
    """Opens the file dialog and returns the chosen path."""
    import webview

    wins = list(webview.windows)
    win = wins[-1] if wins else get_window()
    LOG.info('dialog: %s windows open, using %r', len(wins),
             getattr(win, 'title', None))
    if win is None:
        return ''

    try:
        chosen = win.create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=False,
            file_types=(texts.say('dialog.tool_packages'),
                        texts.say('dialog.all_files')))
    except Exception:
        LOG.exception('dialog: the choice failed')
        return ''
    LOG.info('dialog: choice %r', chosen)

    if not chosen:
        return ''
    if isinstance(chosen, (list, tuple)):
        return chosen[0] if chosen else ''
    return str(chosen)


def catalog_details(entry: dict) -> dict:
    return services.catalog_details(entry)


def package_details(what) -> dict:
    return services.package_details(what)


def file_details(path: str) -> dict:
    return services.file_details(path)


def package_installed(ident: str) -> bool:
    from . import package
    from .settings import tools_dir

    return package.installed(tools_dir(), ident)


def install_tool_package(path: str, expected_id: str = "",
                         confirm: bool = False) -> dict:
    result = services.install_package(path, expected_id=expected_id,
                                      confirm=confirm)
    refresh()
    return result


def catalog_read() -> dict:
    return services.catalog_read()


def catalog_install(ident: str, confirm: bool = False) -> dict:
    result = services.catalog_install(ident, confirm=confirm)
    refresh()
    return result


def update_tool(ident: str) -> dict:
    result = services.update_tool(ident)
    refresh()
    return result


def close_settings_window() -> str:
    """Closes the settings window - JS `window.close()` does not do it."""
    try:
        import webview
    except Exception:
        LOG.exception('close window: webview is not available')
        return ''
    global _SETTINGS_WINDOW

    target = _SETTINGS_WINDOW
    if target is None or target not in list(getattr(webview, 'windows', [])):
        others = [w for w in getattr(webview, 'windows', []) if w is not _WINDOW]
        target = others[-1] if others else None
    if target is None:
        return ''
    try:
        target.destroy()
    except Exception:
        LOG.exception('close window: destroy failed')
        return ''
    if target is _SETTINGS_WINDOW:
        _SETTINGS_WINDOW = None
    return 'closed'
