from __future__ import annotations

import ctypes
import json
import logging
import os
import re
import shutil
import sys
import threading
from contextlib import contextmanager

from . import core, i18n, runner, texts
from . import tool_ui as ui_contract
from .settings import (Settings, apply_delete, config_dir, tools_dir,
                       uninstall_tool)

LOG = logging.getLogger(__name__)

STATE = {'tools': [], 'settings': {}, 'running': None, 'result': None}
_WINDOW = None
_RUN_LOCK = threading.Lock()


@contextmanager
def _busy_guard():
    """Holds the run lock for one start or action; yields whether it was won."""
    if not _RUN_LOCK.acquire(blocking=False):
        yield False
        return
    try:
        yield True
    finally:
        _RUN_LOCK.release()


def _busy() -> dict:
    return {'text': texts.say('error.tool_busy'), 'actions': [], 'data': {},
            'error': True}


def _window():
    return _WINDOW


def set_window(window_obj) -> None:
    global _WINDOW
    _WINDOW = window_obj


def _manifest(folder) -> dict:
    try:
        with open(os.path.join(folder, 'tool.json'), encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except Exception:
        LOG.exception('manifest of %s unreadable', folder)
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: str(data[k]) for k in ('version', 'author', 'sha256')
            if data.get(k)}


def _tool_name(w) -> str:
    """The name the tool ships for the current language, else its own."""
    key = f"{w.id}.name"
    lang_table = i18n.table(i18n.get_lang())
    if key in lang_table:
        return lang_table[key]
    return w.name


def _read_state() -> dict:
    cfg = Settings.load()
    texts.set_language(cfg.language)
    found = core.find_tools()
    i18n.reset_tools()
    for w in found:
        i18n.add_tool(w.folder, w.id)
    own = {os.path.normcase(os.path.abspath(e.get('path', '')))
           for e in cfg.own_tools if isinstance(e, dict)}
    root = os.path.normcase(os.path.abspath(tools_dir()))

    def is_own(folder):
        path = os.path.normcase(os.path.abspath(folder))
        return path in own or os.path.dirname(path) == root

    STATE['tools'] = [dict(_manifest(w.folder),
                           id=w.id, name=_tool_name(w), beta=w.beta,
                           error=w.error,
                           on=cfg.tool_is_enabled(w.id),
                           own=is_own(w.folder),
                           ready=w.check()[0], reason=w.check()[1])
                      for w in found]
    STATE['settings'] = {'language': cfg.language,
                         'tools_enabled': cfg.tools_enabled,
                         'theme': cfg.theme,
                         'accent': cfg.accent,
                         'gui': cfg.gui,
                         'dry_run': bool(cfg.dry_run),
                         'texts': ui_texts(cfg.language)}
    return STATE


def state() -> dict:
    return _read_state()


def _pack(res) -> dict:
    """Normalises a tool result into the keys the UI reads."""
    out = {'text': '', 'actions': [], 'data': {}, 'error': False}
    if isinstance(res, dict):
        out['text'] = str(res.get('text') or '')
        out['actions'] = res.get('actions') or []
        out['data'] = res.get('data') or {}
        out['error'] = bool(res.get('error', False))
    elif res is not None:
        out['text'] = str(res)
    return out


def _find_tool(wid: str):
    for w in core.find_tools():
        if w.id == wid:
            return w
    return None


def _is_enabled(tool) -> bool:
    return core.enabled(tool)


def tool_ui(wid: str) -> dict:
    """Read the normalized ui tree of a tool, or the fallback signal."""
    tool = _find_tool(wid)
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
        kwargs = runner.start_kwargs(tool, tool.id, values) if values else {}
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
    with _busy_guard() as held:
        if not held:
            return _busy()
        for w in core.find_tools():
            if w.id != wid:
                continue
            if not _is_enabled(w):
                return {'text': texts.say('error.tool_off'), 'actions': [],
                        'data': {}, 'error': True}
            ok, reason = w.check()
            if not ok:
                return {'text': reason, 'actions': [], 'data': {}, 'error': True}
            STATE['running'] = wid
            try:
                out = runner.start_tool(w, wid)
                if out.get('ok'):
                    result = _pack(out.get('result'))
                else:
                    result = _pack({'text': runner.describe(out),
                                    'error': True})
            finally:
                STATE['running'] = None
            STATE['result'] = result
            return result
        return {'text': texts.say('error.unknown_tool', id=wid), 'actions': [],
                'data': {}, 'error': True}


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


def _pick_folder(win) -> str:
    import webview

    try:
        chosen = win.create_file_dialog(webview.FileDialog.FOLDER)
    except Exception:
        LOG.exception('dialog: folder choice failed')
        return ''
    return (chosen[0] if chosen else '') or ''


def choose_tool_folder() -> str:
    win = _window()
    if win is None:
        return ''
    return _pick_folder(win)


def ui_texts(lang: str) -> dict:
    """Every text the window and the settings page may show."""
    texts.set_language(lang)
    return {k: texts.say(k) for k in texts.all_keys()}


def settings_texts(lang: str) -> dict:
    return ui_texts(lang)


def settings_read() -> dict:
    from . import VERSION

    cfg = Settings.load()

    found = []
    loaded = core.find_tools()
    for w in loaded:
        found.append({'id': w.id, 'name': w.name, 'path': w.folder,
                      'beta': w.beta, 'on': cfg.tool_is_enabled(w.id)})

    listed = {os.path.normcase(w.folder) for w in loaded}
    own = []
    for entry in cfg.own_tools:
        if not isinstance(entry, dict):
            continue
        path = str(entry.get('path') or '')
        if os.path.normcase(os.path.abspath(path or '.')) in listed:
            continue
        own.append(dict(entry))

    return {
        'language': cfg.language,
        'theme': cfg.theme,
        'accent': cfg.accent,
        'gui': cfg.gui,
        'dry_run': bool(cfg.dry_run),
        'version': VERSION,
        'tools': found,
        'own_tools': own,
        'texts': settings_texts(cfg.language),
    }


def settings_set_language(lang: str) -> dict:
    cfg = Settings.load()
    cfg.language = lang if lang in ('de', 'en') else 'en'
    cfg.save()
    texts.set_language(cfg.language)
    return _read_state()


def settings_set_gui(gui: str) -> dict:
    from .settings import GUI_MODES

    cfg = Settings.load()
    value = str(gui or '').strip().lower()
    cfg.gui = value if value in GUI_MODES else 'modern'
    cfg.save()
    return _read_state()


def update_check(force: bool = True) -> dict:
    from . import updater

    cfg = Settings.load()
    info = dict(updater.check_for_update(config_dir(), force=bool(force)))
    info['ok'] = not bool(info.get('error'))
    info['message'] = updater.describe(info, cfg.language)
    return info


def update_install() -> dict:
    from . import updater

    cfg = Settings.load()
    info = dict(updater.check_for_update(config_dir(), force=True))
    lang = cfg.language
    result = {'ok': False, 'status': 'error', 'restart': False,
              'message': updater.describe(info, lang), 'info': info}
    if info.get('error'):
        return result
    if not info.get('available'):
        result.update(ok=True, status='current')
        return result
    root = updater.source_root()
    if root:
        ok, line = updater.pull_source(root)
        result.update(ok=ok, status='pulled' if ok else 'pull_failed',
                      restart=ok, message=line)
        return result
    if os.name == 'nt':
        from .installer import current_install_dir

        applied = updater.apply_update(info, current_install_dir())
        ok = bool(applied.get('ok'))
        result.update(ok=ok, status='installed' if ok else 'install_failed',
                      restart=ok, path=applied.get('path', ''),
                      message=applied.get('error') or applied.get('path') or '')
        return result
    applied = updater.apply_wheel_update(info, config_dir())
    ok = bool(applied.get('ok'))
    result.update(ok=ok, status='installed' if ok else 'install_failed',
                  restart=ok, path=applied.get('path', ''),
                  message=applied.get('error') or applied.get('path') or '')
    return result


def settings_set_theme(theme: str) -> dict:
    from .settings import THEMES

    cfg = Settings.load()
    value = str(theme or '').strip().lower()
    cfg.theme = value if value in THEMES else 'system'
    cfg.save()
    return _read_state()


def settings_set_accent(accent: str) -> dict:
    """An empty accent restores the default palette."""
    cfg = Settings.load()
    value = str(accent or '').lower()
    cfg.accent = value if re.fullmatch(r'#[0-9a-f]{6}', value) else ''
    cfg.save()
    return _read_state()


def settings_tool_add(path: str) -> dict:
    cfg = Settings.load()
    message = cfg.tool_add(path)
    if message != 'ok':
        return {'ok': False, 'error': message}
    cfg.save()
    core.reload_tools()
    return {'ok': True, 'own_tools': cfg.own_tools,
            'tools': _read_state()['tools']}


def settings_tool_remove(path: str) -> dict:
    target = os.path.abspath(str(path or "").strip())
    install_root = os.path.abspath(tools_dir())
    inside = os.path.dirname(target) == install_root
    plan = uninstall_tool(target, "", purge=inside)
    deleted = apply_delete(plan, inside)
    core.reload_tools()
    refresh()
    state = _read_state()
    return {'ok': bool(plan.get('listed') or deleted),
            'deleted': deleted, 'own_tools': plan.get('own_tools', []),
            'tools': state['tools']}


def remove_tool(wid: str) -> dict:
    target = None
    for w in core.find_tools():
        if w.id == wid:
            target = os.path.abspath(w.folder)
            break
    if target is None:
        return {'ok': False, 'deleted': False, 'tools': _read_state()['tools']}

    install_root = os.path.abspath(tools_dir())
    inside = os.path.dirname(target) == install_root
    plan = uninstall_tool(target, wid, purge=inside)
    deleted = apply_delete(plan, inside)

    core.reload_tools()
    refresh()
    state = _read_state()
    return {'ok': bool(plan.get('listed') or deleted), 'deleted': deleted,
            'tools': state['tools']}


def refresh() -> None:
    win = _window()
    if win is None:
        return
    try:
        win.evaluate_js('scrinium.state(' +
                        json.dumps(_read_state()).replace('</', '<\\/') + ')')
    except Exception:
        LOG.exception('refresh: the window did not take the state')


def _count(value, default: int = 0) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _preview_out(files: list, checked: int, moved: int, skipped: int,
                 error: str = '') -> dict:
    out = {'files': files, 'checked': checked, 'moved': moved,
           'skipped': skipped}
    if error:
        out['error'] = error
    return out


def preview(wid: str) -> dict:
    for w in core.find_tools():
        if w.id != wid:
            continue
        if not _is_enabled(w):
            return _preview_out([], 0, 0, 0, texts.say('error.tool_off'))
        if w.module is None:
            return _preview_out([], 0, 0, 0)
        preview_fn = getattr(w.module, 'preview', None)
        if not callable(preview_fn):
            return _preview_out([], 0, 0, 0)
        try:
            raw = preview_fn()
        except Exception as exc:
            LOG.exception('tool %s crashed in preview()', w.id)
            return _preview_out([], 0, 0, 0, str(exc))
        if not isinstance(raw, dict):
            return _preview_out([], 0, 0, 0)
        files = []
        for d in (raw.get('files') or []):
            if not isinstance(d, dict):
                continue
            files.append({'name': str(d.get('name', '')),
                          'target': d.get('target') or '',
                          'reason': d.get('reason') or '',
                          'size': d.get('size', 0)})
        checked = _count(raw.get('checked'), len(files))
        moved = _count(raw.get('moved'))
        skipped = _count(raw.get('skipped'))
        return _preview_out(files[:200], checked, moved, skipped)
    return _preview_out([], 0, 0, 0)


def action(wid: str, key: str) -> dict:
    with _busy_guard() as held:
        if not held:
            return _busy()
        for w in core.find_tools():
            if wid and w.id != wid:
                continue
            if not _is_enabled(w):
                return {'text': texts.say('error.tool_off'), 'actions': [],
                        'data': {}, 'error': True}
            if w.module is None:
                continue
            run_action = getattr(w.module, 'run_action', None)
            if not callable(run_action):
                continue
            kwargs = (runner.call_kwargs(w, w.id)
                      if runner.takes_kwargs(w, 'run_action') else {})
            out = runner.call(w, 'run_action', [key], kwargs)
            if out.get('ok'):
                result = out.get('result')
                if isinstance(result, dict):
                    return _pack(result)
                return {'text': str(result), 'actions': [], 'data': {},
                        'error': False}
            return {'text': runner.describe(out), 'actions': [], 'data': {},
                    'error': True}
        return {'text': texts.say('error.unknown_action'), 'actions': [],
                'data': {}, 'error': True}


def open_settings() -> str:
    import webview

    from .window import _bg_color, bridge_api, round_later, transparent_needed

    title = texts.say('settings.title')

    html = _settings_html()
    if not html:
        print(texts.say("bridge.no_settings"))
        return ''
    if _window() is None:
        print(texts.say("bridge.no_window"))
        return ''

    try:
        webview.create_window(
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
    win = wins[-1] if wins else _window()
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


def _details(ok: bool, message: str, name: str = '', version: str = '',
             author: str = '', ident: str = '', source: str = '',
             warn: bool = False, **extra) -> dict:
    """What the confirm dialog shows before code is unpacked into the tools dir."""
    out = {'ok': ok, 'message': message, 'name': name, 'version': version,
           'author': author, 'id': ident, 'source': source, 'warn': warn}
    out.update(extra)
    return out


def catalog_details(entry: dict) -> dict:
    """Name, version, author, id and repo of a catalogue row, before downloading."""
    from . import catalog

    ident = str(entry.get('id') or '')
    row = entry if entry.get('repo') else None
    if row is None:
        ok, _message, rows = catalog.load()
        if ok:
            row = catalog.find(rows, ident)
    if row is None:
        return _details(False, 'unknown_tool', ident=ident)
    return _details(True, 'ok',
                    name=str(row.get('name') or ident),
                    version=str(row.get('version') or ''),
                    author=str(row.get('author') or ''),
                    ident=ident, source=str(row.get('repo') or ''),
                    warn=True,
                    checksum=str(row.get('sha256') or ''),
                    tag=str(row.get('tag') or ''),
                    replace=package_installed(ident))


def package_details(what) -> dict:
    """Details for a .tool file, or for a catalogue entry by id."""
    if isinstance(what, dict):
        path = str(what.get('file') or '')
        if path:
            return file_details(path)
        return catalog_details(what)
    return file_details(str(what or ''))


def file_details(path: str) -> dict:
    """Name, version, author, id and source of a .tool file, not unpacked."""
    from . import package

    ok, message, manifest = package.check(path)
    if not ok:
        return _details(False, message, source=os.path.abspath(path))
    ident = str(manifest.get('id', '')).strip()
    return _details(True, 'ok',
                    name=str(manifest.get('name', '') or ident),
                    version=str(manifest.get('version', '')),
                    author=str(manifest.get('author', '')),
                    ident=ident, source=os.path.abspath(path),
                    warn=True,
                    replace=package.installed(tools_dir(), ident))


def package_installed(ident: str) -> bool:
    from . import package

    return package.installed(tools_dir(), ident)


def install_tool_package(path: str, expected_id: str = "",
                         confirm: bool = False) -> dict:
    """Unpacks a package, refusing to overwrite a tool without confirmation."""
    from . import package

    ok, _message, manifest = package.check(path)
    if not ok:
        return {'ok': False, 'message': _message}
    ident = str(manifest.get('id', '')).strip()
    if expected_id and ident != str(expected_id):
        return {'ok': False, 'message': 'id_mismatch', 'expected': expected_id}
    if package.installed(tools_dir(), ident) and not confirm:
        return {'ok': False, 'message': 'already_installed', 'id': ident,
                'name': str(manifest.get('name', ident)),
                'version': str(manifest.get('version', '')),
                'replace': True}

    result = package.install(path, tools_dir())
    if not result.get('ok'):
        return _pkg(result)

    cfg = Settings.load()
    where = result.get('path') or ''
    message = cfg.tool_add(where)
    base = os.path.abspath(tools_dir())
    if message not in ('ok', 'already_installed'):
        if where and os.path.dirname(os.path.abspath(where)) == base:
            shutil.rmtree(where, ignore_errors=True)
        return {'ok': False, 'message': message, 'path': where}
    cfg.save()
    core.reload_tools()
    out = _pkg(result)
    out['tools'] = _read_state()['tools']
    refresh()
    return out


def _pkg(result: dict) -> dict:
    return dict(result)


def _catalog_source() -> tuple[bool, str, list[dict]]:
    """The catalogue online first, else the copy kept on disk."""
    from . import catalog
    from .commands.shared import _catalog_rows

    ok, message, rows = _catalog_rows()
    if not ok:
        return False, message, []
    return True, message, rows


def _version_of(ident: str) -> str:
    for tool in _read_state()['tools']:
        if tool.get('id') == ident:
            return str(tool.get('version') or '')
    return ""


def catalog_read() -> dict:
    ok, message, rows = _catalog_source()
    return {'ok': ok, 'message': message, 'entries': _mark_installed(rows)}


def _mark_installed(rows: list[dict]) -> list[dict]:
    """Flags what is installed right now; a row at another version can update."""
    present = {tool.get('id'): tool for tool in _read_state()['tools']}
    for row in rows:
        tool = present.get(row['id'])
        row['installed'] = tool is not None
        row['update'] = bool(tool and row.get('version')
                             and tool.get('version')
                             and str(tool.get('version')) != row['version'])
    return rows


def catalog_install(ident: str, confirm: bool = False) -> dict:
    """Installs a catalogue entry; replacing an installed tool needs confirm."""
    import shutil
    import tempfile

    from . import catalog

    ok, message, rows = _catalog_source()
    if not ok:
        return {'ok': False, 'message': message, 'entries': []}

    entry = next((row for row in rows if row['id'] == ident), None)
    if entry is None:
        return {'ok': False, 'message': 'unknown_tool', 'entries': rows}

    folder = tempfile.mkdtemp(prefix='scrinium_catalog_')
    path = os.path.join(folder, entry['asset'])
    try:
        ok, message = catalog.download(entry, path)
        if not ok:
            return {'ok': False, 'message': message, 'entries': rows}
        result = install_tool_package(path, expected_id=entry['id'],
                                      confirm=bool(confirm))
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    result['entries'] = _mark_installed(rows)
    return result


def update_tool(ident: str) -> dict:
    """Updates one installed tool to the catalogue version and names old -> new."""
    old = _version_of(ident)
    result = catalog_install(ident, confirm=True)
    result['id'] = ident
    result['old'] = old
    if result.get('ok'):
        result['new'] = str(result.get('version') or '')
        result['text'] = texts.say('settings.catalog_updated', id=ident,
                                   old=old or '?', new=result['new'] or '?')
    return result


def close_settings_window() -> str:
    """Closes the settings window - JS `window.close()` does not do it."""
    try:
        import webview
    except Exception:
        LOG.exception('close window: webview is not available')
        return ''
    win = _WINDOW
    others = [w for w in getattr(webview, 'windows', []) if w is not win]
    if not others:
        return ''
    try:
        others[-1].destroy()
    except Exception:
        LOG.exception('close window: destroy failed')
        return ''
    return 'closed'
