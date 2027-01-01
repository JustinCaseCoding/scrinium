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
from . import runner, tool_ui as ui_contract
from .settings import Settings

_tool_name = services.tool_name
_count = services._count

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
    tool = _find_tool(wid)
    if tool is None:
        return {'ok': False, 'text': '', 'ui': None, 'updates': {},
                'error': texts.say('error.unknown_tool', id=wid), 'trace': ''}
    if not _is_enabled(tool):
        return {'ok': False, 'text': '', 'ui': None, 'updates': {},
                'error': texts.say('error.tool_off'), 'trace': ''}
    from . import tool_commands

    macros = tool_commands.declared_macros(getattr(tool, 'module', None))
    name = str(key or '')
    if name in macros:
        out = console_macro(wid, macros[name])
        return {'ok': bool(out.get('ok')), 'text': out.get('text') or '',
                'ui': None, 'updates': {}, 'steps': out.get('steps') or []}
    result = ui_contract.event(tool, name, values)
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


def _console_append(wid: str, level: str, text: str, details: str = "") -> dict:
    from . import console_history

    return console_history.append(wid, level, text, details)


def console_lines(wid: str = "", level: str = "", search: str = "",
                  since: int = 0) -> dict:
    """The console lines of one tool or all of them, plus the known tabs."""
    from . import console_history

    rows = console_history.lines(wid, level, search, since)
    return {'ok': True, 'lines': rows, 'tabs': console_history.known(),
            'last': console_history.last_id()}


def console_clear(wid: str = "") -> dict:
    from . import console_history

    removed = console_history.clear(wid)
    return {'ok': True, 'removed': removed, 'tabs': console_history.known(),
            'last': console_history.last_id()}


def tool_commands(wid: str) -> dict:
    """Every command a tool offers: its own plus the shared built-ins."""
    from . import tool_commands

    cfg = Settings.load()
    tool = _find_tool(wid)
    if tool is None:
        return {'ok': False, 'id': wid, 'commands': [],
                'error': texts.say('error.unknown_tool', id=wid)}
    return {'ok': True, 'id': wid, 'commands': tool_commands.for_tool(tool, cfg.language)}


def command_palette() -> dict:
    """Every command of every enabled tool, one flat list for Ctrl+K."""
    from . import tool_commands

    cfg = Settings.load()
    rows = []
    for tool in core.find_tools():
        if not _is_enabled(tool):
            continue
        for entry in tool_commands.for_tool(tool, cfg.language):
            row = dict(entry)
            row['tool'] = tool.id
            row['tool_name'] = _tool_name(tool)
            rows.append(row)
    return {'ok': True, 'commands': rows}


def dry_run(on: bool | None = None) -> dict:
    """Read or switch the global dry-run flag: every tool then previews only."""
    cfg = Settings.load()
    if on is not None:
        cfg.dry_run = bool(on)
        cfg.save()
    return {'ok': True, 'dry_run': bool(cfg.dry_run)}


def console_set(on_start: str | None = None, width: int | None = None,
                collapsed: bool | None = None) -> dict:
    """Save the console preference: start mode, panel width or folded state."""
    state = services.set_console(on_start, width, collapsed)
    settings = state.get('settings') or {}
    return {'ok': True, 'console_on_start': settings.get('console_on_start'),
            'console_width': settings.get('console_width'),
            'console_collapsed': settings.get('console_collapsed')}


def simple_view(on: bool | None = None) -> dict:
    """Read or switch the simple view that hides sidebar and console."""
    state = services.set_simple_view(on)
    settings = state.get('settings') or {}
    return {'ok': True, 'simple_view': bool(settings.get('simple_view'))}


def export_toolcfg(path: str = '') -> dict:
    """Write settings and rules to a .toolcfg file; empty path picks a name."""
    from . import toolcfg

    target = str(path or '').strip() or toolcfg.default_path()
    result = services.export_toolcfg(target)
    refresh()
    return result


def import_toolcfg(path: str = '') -> dict:
    """Merge a .toolcfg file into the settings; empty path asks the dialog."""
    from . import toolcfg
    from .settings import TOOLCFG_SUFFIX

    target = str(path or '').strip()
    if not target:
        target = _choose_toolcfg()
    if not target:
        return {'ok': False, 'message': 'cancelled', 'applied': []}
    if not target.lower().endswith(TOOLCFG_SUFFIX) \
            and not target.lower().endswith('.json'):
        target = os.path.splitext(target)[0] + TOOLCFG_SUFFIX
    result = services.import_toolcfg(target)
    if result.get('ok'):
        refresh()
    return result


def _choose_toolcfg() -> str:
    """The file dialog for a .toolcfg, the same for import and export."""
    import webview

    win = get_window()
    if win is None:
        return ''
    try:
        chosen = win.create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=False,
            file_types=('Scrinium settings (*.toolcfg)', 'All files (*.*)'))
    except Exception:
        LOG.exception('dialog: the toolcfg choice failed')
        return ''
    if isinstance(chosen, (list, tuple)):
        return chosen[0] if chosen else ''
    return str(chosen or '')


def watch_tool(wid: str) -> dict:
    """True when a tool's files changed since the window last asked."""
    return services.tool_changed(wid)


def watch_seed(wid: str) -> dict:
    """Mark the current state of a tool as seen, so the first poll is quiet."""
    tool = _find_tool(wid)
    if tool is None:
        return {'ok': False, 'id': wid}
    services.watch_seed(tool.folder)
    return {'ok': True, 'id': wid}


def _call_declared(tool, name: str, fn, args: list[str], values: dict,
                   dry: bool) -> dict:
    """Call a command function from the tool's COMMANDS table."""
    kwargs = {}
    if values and runner.takes_kwargs(tool, name, fn=fn):
        kwargs = runner.call_kwargs(tool, tool.id)
        kwargs.update(values)
    return runner.call(tool, name, list(args), kwargs, dry=dry,
                       fn_override=fn)


def _command_call(tool, name: str, args: list[str], values: dict,
                  dry: bool) -> dict:
    """Run one named command: a tool command, a built-in or a ui_event."""
    from . import tool_commands

    module = tool.module
    own = tool_commands._declared(module)
    if name in own:
        spec = own[name]
        fn = spec[0] if isinstance(spec, (list, tuple)) and spec else (
            spec.get('fn') if isinstance(spec, dict) else spec)
        if callable(fn):
            return _call_declared(tool, name, fn, args, values, dry)
        if callable(getattr(module, 'ui_event', None)) or callable(getattr(module, 'run_action', None)):
            return {'ok': True, 'ui': True, 'text': '', 'updates': {}}
    if dry and name == 'run':
        if callable(getattr(module, 'preview', None)):
            name = 'preview'
        else:
            return {'ok': True, 'result': {'text': texts.say('console.dry_only', label='run'),
                                           'actions': [], 'data': {}, 'error': False},
                    'dry': True, 'preview_missing': True}
    if name == 'run' and callable(getattr(module, 'start', None)):
        if not values:
            # go through the shared start so progress and cancel reach the tool
            result = services.start(tool.id)
            if result.get('error') is False or not result.get('error'):
                return {'ok': True, 'result': result}
            return {'ok': False, 'result': result,
                    'error': result.get('text') or ''}
        kwargs = runner.start_kwargs(tool, tool.id, values)
        return runner.call(tool, 'start', [], kwargs, dry=False)
    if name == 'preview':
        if not callable(getattr(module, 'preview', None)):
            return {'ok': False, 'error': texts.say('console.tool_has_no_command',
                                                   id=tool.id, name=name)}
        return runner.call(tool, 'preview', [], {}, dry=False)
    if name == 'undo':
        if not callable(getattr(module, 'run_action', None)):
            return {'ok': False, 'error': texts.say('console.tool_has_no_command',
                                                   id=tool.id, name=name)}
        if dry:
            return {'ok': False, 'error': 'dry mode does not execute actions',
                    'result': None}
        return runner.call(tool, 'run_action', ['undo'],
                           runner.call_kwargs(tool, tool.id)
                           if runner.takes_kwargs(tool, 'run_action') else {})
    if name == 'history':
        rows = console_lines(tool.id, '', '', 0)['lines']
        return {'ok': True, 'result': {'text': texts.say('console.tool_result',
                                                        id=tool.id, name='history',
                                                        text=f'{len(rows)} lines'),
                                      'actions': [], 'data': {'lines': len(rows)},
                                      'error': False}}
    if name == 'help':
        cmds = tool_commands.for_tool(tool, Settings.load().language)
        names = ', '.join(entry['name'] for entry in cmds)
        return {'ok': True, 'result': {'text': texts.say('console.tool_commands_hint',
                                                        names=names),
                                      'actions': [], 'data': {'commands': [e['name'] for e in cmds]},
                                      'error': False}}
    if callable(getattr(module, 'ui_event', None)) or callable(getattr(module, 'run_action', None)):
        return {'ok': True, 'ui': True, 'text': '', 'updates': {}}
    return {'ok': False, 'error': texts.say('console.tool_has_no_command',
                                           id=tool.id, name=name)}


def console_command(wid: str, name: str, args=None, values=None) -> dict:
    """One command from a button, the console input or the palette.

    Every path lands here, so a button can never call something the console
    cannot, and a dangerous command is confirmed by the caller before this
    runs. In dry mode a run becomes a preview; the result is logged to the
    tool's console.
    """
    from . import tool_commands

    words = [str(word) for word in list(args or [])][:24]
    data = values if isinstance(values, dict) else {}
    key = tool_commands.clean_name(name)
    tool = _find_tool(wid)
    if tool is None:
        return {'ok': False, 'text': '', 'error': texts.say('error.unknown_tool', id=wid),
                'line': None}
    if not key:
        return {'ok': False, 'text': '', 'error': texts.say('console.unknown_command', name=name),
                'line': None}
    if not _is_enabled(tool):
        msg = texts.say('error.tool_off')
        line = _console_append(wid, 'error', msg)
        return {'ok': False, 'text': msg, 'error': msg, 'line': line}
    macros = tool_commands.declared_macros(getattr(tool, 'module', None))
    if key in macros:
        if _MACRO_DEPTH[0] > 0:
            msg = texts.say('console.unknown_command', name=name)
            return {'ok': False, 'text': msg, 'error': msg,
                    'line': _console_append(wid, 'error', msg)}
        return console_macro(wid, macros[key])
    dry = bool(Settings.load().dry_run)
    out = _command_call(tool, key, words, data, dry)
    if out.get('ui'):
        result = tool_ui_event(wid, key, data)
        text = str(result.get('text') or result.get('error') or '')
        level = 'info' if result.get('ok') else 'error'
        if text:
            result['line'] = _console_append(wid, level, text,
                                             str(result.get('trace') or ''))
        return result
    ok = bool(out.get('ok'))
    text = runner.describe(out)
    raw = out.get('result') if isinstance(out.get('result'), dict) else None
    is_preview = key == 'preview' or (dry and key == 'run')
    if is_preview and ok and raw is not None and 'files' in raw:
        preview_out = _preview_pack(raw)
        line = _console_append(wid, 'ok' if key == 'preview' else 'warn',
                               text or texts.say('console.done'))
        result = {'ok': True, 'text': text, 'preview': preview_out, 'line': line}
        if raw.get('actions'):
            result['actions'] = raw['actions']
        if dry and key == 'run':
            result['dry'] = True
        return result
    level = 'ok' if ok else 'error'
    if dry and key == 'run' and ok:
        level = 'warn'
    line = _console_append(wid, level, text, str(out.get('trace') or ''))
    result = {'ok': ok, 'text': text, 'line': line}
    if out.get('trace'):
        result['trace'] = out['trace']
    if raw is not None:
        result['data'] = raw.get('data') or {}
        if raw.get('actions'):
            result['actions'] = raw['actions']
    if dry and key == 'run':
        result['dry'] = True
    return result


def _preview_pack(raw: dict) -> dict:
    files = []
    for d in (raw.get('files') or [])[:200]:
        if not isinstance(d, dict):
            continue
        files.append({'name': str(d.get('name', '')),
                      'target': d.get('target') or '',
                      'reason': d.get('reason') or '',
                      'size': d.get('size', 0)})
    return {'files': files,
            'checked': _count(raw.get('checked'), len(files)),
            'moved': _count(raw.get('moved')),
            'skipped': _count(raw.get('skipped'))}


_MACRO_DEPTH = [0]


def console_macro(wid: str, steps=None) -> dict:
    """Run several commands in order, each step visible in the console.

    A step is a name or a dict with name, args and only_on_success. The macro
    stops at the first failing step unless only_on_success is false.
    """
    from . import tool_commands

    rows = []
    for step in list(steps or [])[:24]:
        if isinstance(step, dict):
            rows.append({'name': str(step.get('name') or ''),
                         'args': [str(a) for a in (step.get('args') or [])][:24],
                         'only_on_success': step.get('only_on_success', True) is not False})
        else:
            rows.append({'name': str(step or ''), 'args': [], 'only_on_success': True})
    results = []
    _MACRO_DEPTH[0] += 1
    try:
        return _run_macro(wid, rows, results, tool_commands)
    finally:
        _MACRO_DEPTH[0] -= 1


def _run_macro(wid: str, rows: list, results: list, tool_commands) -> dict:
    for index, step in enumerate(rows, 1):
        name = tool_commands.clean_name(step['name'])
        if not name:
            results.append({'step': index, 'ok': False, 'text': '',
                            'error': texts.say('console.unknown_command', name=step['name'])})
            break
        _console_append(wid, 'info', texts.say('console.macro_step', n=index, label=name))
        out = console_command(wid, name, step['args'], {})
        results.append({'step': index, 'ok': bool(out.get('ok')),
                        'text': out.get('text') or '', 'error': out.get('error') or ''})
        if not out.get('ok') and step['only_on_success']:
            break
    ok = all(row.get('ok') for row in results)
    text = texts.say('console.macro_done', count=len(results))
    line = _console_append(wid, 'ok' if ok else 'error', text)
    return {'ok': ok, 'text': text, 'steps': results, 'line': line}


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
