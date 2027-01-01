"""What the window and the console do to tools, in one place.

The bridge and the console subcommands call these functions instead of
carrying their own copy of start, install, toggle, remove, preview, run
and upgrade. Every function takes and returns plain data; the window
adds its own view state on top, the console prints it.

The tool id always comes from :func:`scrinium.core.manifest_id`: the
validated ``tool.json`` id, else the folder name. A tool installed from
the catalogue lives in ``tools/<id>`` and nowhere else; ``own_tools`` in
``config.json`` only adds folders that live somewhere else.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
import threading
from contextlib import contextmanager

from . import catalog, core, i18n, package, runner, texts
from . import settings as settings_mod
from .settings import Settings, tools_dir

LOG = logging.getLogger(__name__)

STATE = {"tools": [], "settings": {}, "running": None, "result": None,
         "progress": None}
_RUN_LOCK = threading.Lock()
_CANCEL_RUN: list = [None]


@contextmanager
def busy_guard():
    """Holds the run lock for one start or action; yields whether it was won."""
    if not _RUN_LOCK.acquire(blocking=False):
        yield False
        return
    try:
        yield True
    finally:
        _RUN_LOCK.release()


def busy() -> dict:
    return {"text": texts.say("error.tool_busy"), "actions": [], "data": {},
            "error": True}


def request_cancel() -> bool:
    """Asks the tool that is running right now to stop at its next step.

    The tool decides: its ``cancelled()`` callback is asked between items.
    Returns True when a cancel request reached a running tool.
    """
    flag = _CANCEL_RUN[0]
    if flag is None:
        return False
    flag.set()
    return True


def _progress_payload(done: int, total: int) -> dict:
    return {"running": STATE.get("running"),
            "progress": {"done": done, "total": total}}


def _publish_progress(wid: str, raw: dict) -> None:
    """Pushes one progress step to the window, when there is one."""
    from . import bridge

    payload = dict(raw)
    payload["id"] = wid
    STATE["progress"] = payload
    win = bridge.get_window()
    if win is None:
        return
    try:
        win.evaluate_js("window.scriniumProgress && window.scriniumProgress("
                        + json.dumps(payload).replace("</", "<\\/") + ")")
    except Exception:
        LOG.exception("progress: the window did not take the step")


def _progress_callbacks(wid: str):
    """The progress(done, total) and cancelled() callbacks handed to start()."""
    def progress(done, total):
        step = {"done": _step_value(done), "total": _step_value(total)}
        _publish_progress(wid, step)

    def cancelled() -> bool:
        flag = _CANCEL_RUN[0]
        return bool(flag is not None and flag.is_set())

    return progress, cancelled


def _step_value(value) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0



def _refused(message: str) -> dict:
    return {"text": message, "actions": [], "data": {}, "error": True}


def pack(res) -> dict:
    """Normalises a tool result into the keys the UI reads."""
    out = {"text": "", "actions": [], "data": {}, "error": False}
    if isinstance(res, dict):
        out["text"] = str(res.get("text") or "")
        out["actions"] = res.get("actions") or []
        out["data"] = res.get("data") or {}
        out["error"] = bool(res.get("error", False))
    elif res is not None:
        out["text"] = str(res)
    return out


# -- tool ids and folders ---------------------------------------------------

def tool_id_for(folder: str) -> str:
    return core.manifest_id(folder)


def entry_id(entry: dict) -> str:
    """:func:`tool_id_for` for an ``own_tools`` style row."""
    path = str(entry.get("path") or "")
    if path:
        return core.manifest_id(path)
    return str(entry.get("name") or "").strip()


def tool_of(target: str):
    """A tool the core knows, by id, folder name or name; hand-copied ones too.

    The window and the console both resolve through the core, not through
    ``own_tools``, so a folder copied into ``tools/`` is found without
    being registered first.
    """
    wanted = str(target or "").strip().lower()
    if not wanted:
        return None
    tools = core.find_tools()
    matchers = (lambda t: t.id.lower() == wanted,
                lambda t: core.tool_id(t.folder).lower() == wanted,
                lambda t: t.name.lower() == wanted)
    for matches in matchers:
        for tool in tools:
            if matches(tool):
                return tool
    return None


def entry_for(entry: dict):
    """:func:`tool_of` for an ``own_tools`` style row."""
    path = str(entry.get("path") or "")
    return tool_of(entry_id(entry) if path else entry.get("name", ""))


def tool_name(w) -> str:
    """The name the tool ships for the current language, else its own."""
    key = f"{w.id}.name"
    lang_table = i18n.table(i18n.get_lang())
    if key in lang_table:
        return lang_table[key]
    return w.name


def manifest(folder) -> dict:
    """The fields of ``tool.json`` the window shows, or ``{}``."""
    try:
        with open(os.path.join(folder, "tool.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return {}
    except Exception:
        LOG.exception("manifest of %s unreadable", folder)
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: str(data[k]) for k in ("version", "author", "sha256", "description")
            if data.get(k)}


def own_entries(cfg=None) -> list[dict]:
    """Installed tools: folders in tools_dir plus the hand-added ones.

    One list for the window, the console and ``scrinium settings``, so all
    of them see a tool copied into ``tools/`` even when it never reached
    ``own_tools``. Folders inside ``tools_dir`` are never stored again.
    """
    cfg = cfg or Settings.load()
    rows = []
    seen = set()
    for tool in core.find_tools():
        folder = os.path.abspath(tool.folder)
        key = os.path.normcase(folder)
        if key in seen:
            continue
        seen.add(key)
        rows.append({"path": folder, "id": tool.id, "name": tool.name,
                     "source": "user",
                     "enabled": cfg.tool_is_enabled(tool.id)})
    for entry in cfg.own_tools:
        if not isinstance(entry, dict):
            continue
        path = str(entry.get("path") or "")
        if not path or os.path.normcase(os.path.abspath(path)) in seen:
            continue
        seen.add(os.path.normcase(os.path.abspath(path)))
        rows.append(entry)
    return rows


def _is_installed(folder: str) -> bool:
    """True for a folder inside tools_dir: no own_tools entry is stored for it."""
    base = os.path.normcase(os.path.abspath(tools_dir()))
    path = os.path.normcase(os.path.abspath(folder))
    return os.path.dirname(path) == base


# -- settings state ---------------------------------------------------------

def settings_state(cfg=None) -> dict:
    cfg = cfg or Settings.load()
    return {"language": cfg.language,
            "tools_enabled": cfg.tools_enabled,
            "theme": cfg.theme,
            "accent": cfg.accent,
            "gui": cfg.gui,
            "dry_run": bool(cfg.dry_run),
            "console_on_start": cfg.console_on_start,
            "console_width": int(cfg.console_width or 0),
            "console_collapsed": bool(cfg.console_collapsed),
            "simple_view": bool(cfg.simple_view),
            "texts": ui_texts(cfg.language)}


def ui_texts(lang: str) -> dict:
    """Every text the window and the settings page may show."""
    texts.set_language(lang)
    return {k: texts.say(k) for k in texts.all_keys()}


def read_state() -> dict:
    """What the window shows: every tool and the settings, read fresh."""
    cfg = Settings.load()
    texts.set_language(cfg.language)
    found = core.find_tools()
    i18n.reset_tools()
    for w in found:
        i18n.add_tool(w.folder, w.id)
    own = {os.path.normcase(os.path.abspath(e.get("path", "")))
           for e in cfg.own_tools if isinstance(e, dict)}
    root = os.path.normcase(os.path.abspath(tools_dir()))

    def is_own(folder):
        path = os.path.normcase(os.path.abspath(folder))
        return path in own or os.path.dirname(path) == root

    STATE["tools"] = [dict(manifest(w.folder),
                           sha256=package.file_checksum(
                               os.path.join(w.folder, "tool.json")),
                           id=w.id, name=tool_name(w), beta=w.beta,
                           error=w.error,
                           on=cfg.tool_is_enabled(w.id),
                           own=is_own(w.folder),
                           ready=w.check()[0], reason=w.check()[1])
                      for w in found]
    STATE["settings"] = settings_state(cfg)
    return STATE


def settings_read() -> dict:
    from . import VERSION

    cfg = Settings.load()
    found = [{"id": w.id, "name": w.name, "path": w.folder, "beta": w.beta,
              "on": cfg.tool_is_enabled(w.id)} for w in core.find_tools()]
    listed = {os.path.normcase(w.folder) for w in core.find_tools()}
    own = [dict(entry) for entry in cfg.own_tools
           if isinstance(entry, dict)
           and os.path.normcase(os.path.abspath(
               str(entry.get("path") or "") or ".")) not in listed]
    return {"language": cfg.language, "theme": cfg.theme, "accent": cfg.accent,
            "gui": cfg.gui, "version": VERSION, "tools": found,
            "own_tools": own,
            "console_on_start": cfg.console_on_start,
            "console_width": int(cfg.console_width or 0),
            "simple_view": bool(cfg.simple_view),
            "texts": ui_texts(cfg.language)}


def _reload() -> dict:
    core.reload_tools()
    return read_state()


def set_language(language: str) -> dict:
    cfg = Settings.load()
    cfg.language = language
    cfg.save()
    texts.set_language(language)
    return read_state()


def set_theme(theme: str) -> dict:
    from .settings import THEMES

    cfg = Settings.load()
    value = str(theme or "").strip().lower()
    cfg.theme = value if value in THEMES else "system"
    cfg.save()
    return read_state()


def set_accent(accent: str) -> dict:
    """An empty accent restores the default palette."""
    import re

    cfg = Settings.load()
    value = str(accent or "").lower()
    cfg.accent = value if re.fullmatch(r"#[0-9a-f]{6}", value) else ""
    cfg.save()
    return read_state()


def set_gui(gui: str) -> dict:
    from .settings import GUI_MODES

    cfg = Settings.load()
    value = str(gui or "").strip().lower()
    cfg.gui = value if value in GUI_MODES else "modern"
    cfg.save()
    return read_state()


def set_console(on_start: str | None = None, width: int | None = None,
                collapsed: bool | None = None) -> dict:
    """The console panel preference: start mode, panel width and last state."""
    from .settings import CONSOLE_ON_START

    cfg = Settings.load()
    if on_start is not None:
        value = str(on_start or "").strip().lower()
        cfg.console_on_start = value if value in CONSOLE_ON_START else "last"
    if width is not None:
        try:
            cfg.console_width = max(0, min(1200, int(width)))
        except (TypeError, ValueError):
            pass
    if collapsed is not None:
        cfg.console_collapsed = bool(collapsed)
    cfg.save()
    return read_state()


def set_simple_view(on: bool | None = None) -> dict:
    """The simple view hides sidebar, console, history and rule editor."""
    cfg = Settings.load()
    if on is not None:
        cfg.simple_view = bool(on)
        cfg.save()
    return read_state()


def export_toolcfg(path: str) -> dict:
    from . import toolcfg

    return toolcfg.export_to(path)


def import_toolcfg(path: str) -> dict:
    from . import toolcfg

    return toolcfg.import_from(path)


def watch_stamp(folder: str) -> tuple:
    """The newest change under a tool folder, so an edit can be noticed."""
    from .core import _stamp

    try:
        return _stamp(folder)
    except OSError:
        return (0.0,)


_WATCHED: dict[str, tuple] = {}


def watch_check(folder: str) -> bool:
    """Compare the folder's stamp with the last one seen; True when it moved."""
    key = os.path.normcase(os.path.abspath(folder))
    current = watch_stamp(folder)
    previous = _WATCHED.get(key)
    _WATCHED[key] = current
    return previous is not None and previous != current


def watch_seed(folder: str) -> None:
    """Remember the current stamp without reporting it as a change."""
    _WATCHED[os.path.normcase(os.path.abspath(folder))] = watch_stamp(folder)


def tool_changed(wid: str) -> dict:
    """True when a tool's files changed since the last time it was read."""
    folder = ""
    tool = tool_of(wid)
    if tool is not None:
        folder = os.path.abspath(tool.folder)
    if not folder:
        return {"ok": False, "id": wid, "changed": False}
    return {"ok": True, "id": wid, "folder": folder,
            "changed": watch_check(folder)}


# -- start, action, preview -------------------------------------------------

def start(wid: str, progress=None, cancel=None) -> dict:
    """Starts one enabled tool with its saved settings.

    The tool is handed ``progress(done, total)`` and ``cancelled()`` when
    its ``start()`` accepts them: the console shows the steps, the window
    too and offers a Cancel button that asks :func:`request_cancel`.
    """
    with busy_guard() as held:
        if not held:
            return busy()
        tool = tool_of(wid)
        if tool is None:
            return _refused(texts.say("error.unknown_tool", id=wid))
        if not core.enabled(tool):
            return _refused(texts.say("error.tool_off"))
        ok, reason = tool.check()
        if not ok:
            return _refused(reason)
        progress_cb, cancel_cb = _progress_callbacks(tool.id)
        STATE["running"] = tool.id
        STATE["progress"] = None
        _CANCEL_RUN[0] = threading.Event()
        try:
            out = runner.start_tool(tool, tool.id,
                                    progress=progress or progress_cb,
                                    cancel=cancel or cancel_cb)
            if out.get("ok"):
                result = pack(out.get("result"))
            else:
                result = pack({"text": runner.describe(out), "error": True})
        finally:
            STATE["running"] = None
            _CANCEL_RUN[0] = None
        STATE["result"] = result
        return result


def action(wid: str, key: str) -> dict:
    """Calls the action button a result offered."""
    with busy_guard() as held:
        if not held:
            return busy()
        for w in core.find_tools():
            if wid and w.id != wid:
                continue
            if not core.enabled(w):
                return _refused(texts.say("error.tool_off"))
            if w.module is None:
                continue
            run_action = getattr(w.module, "run_action", None)
            if not callable(run_action):
                continue
            kwargs = (runner.call_kwargs(w, w.id)
                      if runner.takes_kwargs(w, "run_action") else {})
            out = runner.call(w, "run_action", [key], kwargs)
            if out.get("ok"):
                result = out.get("result")
                if isinstance(result, dict):
                    return pack(result)
                return {"text": str(result), "actions": [], "data": {},
                        "error": False}
            return pack({"text": runner.describe(out), "error": True})
        return _refused(texts.say("error.unknown_action"))


def _count(value, default: int = 0) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _preview_out(files: list, checked: int, moved: int, skipped: int,
                 error: str = "") -> dict:
    out = {"files": files, "checked": checked, "moved": moved,
           "skipped": skipped}
    if error:
        out["error"] = error
    return out


def preview(wid: str) -> dict:
    """What one tool would do, normalised for the window."""
    for w in core.find_tools():
        if w.id != wid:
            continue
        if not core.enabled(w):
            return _preview_out([], 0, 0, 0, texts.say("error.tool_off"))
        if w.module is None:
            return _preview_out([], 0, 0, 0)
        preview_fn = getattr(w.module, "preview", None)
        if not callable(preview_fn):
            return _preview_out([], 0, 0, 0)
        try:
            raw = preview_fn()
        except Exception as exc:
            LOG.exception("tool %s crashed in preview()", w.id)
            return _preview_out([], 0, 0, 0, str(exc))
        if not isinstance(raw, dict):
            return _preview_out([], 0, 0, 0)
        files = []
        for d in (raw.get("files") or []):
            if not isinstance(d, dict):
                continue
            files.append({"name": str(d.get("name", "")),
                          "target": d.get("target") or "",
                          "reason": d.get("reason") or "",
                          "size": d.get("size", 0)})
        checked = _count(raw.get("checked"), len(files))
        moved = _count(raw.get("moved"))
        skipped = _count(raw.get("skipped"))
        return _preview_out(files[:200], checked, moved, skipped)
    return _preview_out([], 0, 0, 0)


# -- toggle, add, remove ----------------------------------------------------

def toggle(wid: str, on: bool) -> dict:
    cfg = Settings.load()
    cfg.toggle_tool(wid, on)
    cfg.save()
    return read_state()


def toggle_entry(entry: dict, on: bool) -> str:
    """Switches the tool an ``own_tools`` row points at; returns its id."""
    ident = entry_id(entry)
    toggle(ident, on)
    return ident


def add_folder(path: str) -> dict:
    """Adds a folder outside tools_dir to own_tools; nothing is copied."""
    cfg = Settings.load()
    message = cfg.tool_add(path)
    if message != "ok":
        return {"ok": False, "error": message}
    cfg.save()
    return {"ok": True, "own_tools": cfg.own_tools,
            "tools": _reload()["tools"]}


def uninstall(path: str, tool_id: str = "", purge: bool = False) -> dict:
    """Takes one tool out of the settings and deletes its folder on request.

    The window passes ``purge`` for a folder inside tools_dir; the console
    only deletes when ``--purge`` was given. Returns ``deleted`` and the
    rows that stayed.
    """
    plan = settings_mod.uninstall_tool(path, tool_id, purge=bool(purge))
    deleted = settings_mod.apply_delete(plan, bool(purge))
    state = _reload()
    return {"id": plan.get("id") or tool_id, "deleted": deleted,
            "own_tools": plan.get("own_tools", []), "tools": state["tools"]}


def remove_by_path(path: str) -> dict:
    """Uninstalls a tool named by its folder.

    A folder inside tools_dir is deleted (owned by scrinium) and dropped
    from the settings; a folder picked by the user stays on disk and only
    leaves own_tools.
    """
    target = os.path.abspath(str(path or "").strip())
    inside = _is_installed(target)
    plan = settings_mod.uninstall_tool(target, "", purge=inside)
    deleted = settings_mod.apply_delete(plan, inside)
    state = _reload()
    return {"ok": bool(plan.get("listed") or deleted), "deleted": deleted,
            "own_tools": plan.get("own_tools", []), "tools": state["tools"]}


def remove(wid: str) -> dict:
    """Uninstalls one tool by id; a folder inside tools_dir is deleted."""
    tool = tool_of(wid)
    if tool is None:
        return {"ok": False, "deleted": False,
                "tools": read_state()["tools"]}
    target = os.path.abspath(tool.folder)
    inside = _is_installed(target)
    plan = settings_mod.uninstall_tool(target, tool.id, purge=inside)
    deleted = settings_mod.apply_delete(plan, inside)
    state = _reload()
    return {"ok": bool(plan.get("listed") or deleted), "deleted": deleted,
            "own_tools": plan.get("own_tools", []), "tools": state["tools"]}


# -- packages and the catalogue --------------------------------------------

def _details(ok: bool, message: str, name: str = "", version: str = "",
             author: str = "", ident: str = "", source: str = "",
             warn: bool = False, **extra) -> dict:
    """What the confirm dialog shows before code is unpacked into the tools dir."""
    out = {"ok": ok, "message": message, "name": name, "version": version,
           "author": author, "id": ident, "source": source, "warn": warn}
    out.update(extra)
    return out


def file_details(path: str) -> dict:
    """Name, version, author, id and source of a .tool file, not unpacked."""
    ok, message, manifest_data = package.check(path)
    if not ok:
        return _details(False, message, source=os.path.abspath(path))
    ident = str(manifest_data.get("id", "")).strip()
    return _details(True, "ok",
                    name=str(manifest_data.get("name", "") or ident),
                    version=str(manifest_data.get("version", "")),
                    author=str(manifest_data.get("author", "")),
                    ident=ident, source=os.path.abspath(path),
                    warn=True,
                    checksum=package.file_checksum(path),
                    replace=package.installed(tools_dir(), ident))


def catalog_details(entry: dict) -> dict:
    """Name, version, author, id and repo of a catalogue row, before downloading."""
    ident = str(entry.get("id") or "")
    row = entry if entry.get("repo") else None
    if row is None:
        ok, _message, rows = catalog.load()
        if ok:
            row = catalog.find(rows, ident)
    if row is None:
        return _details(False, "unknown_tool", ident=ident)
    return _details(True, "ok",
                    name=str(row.get("name") or ident),
                    version=str(row.get("version") or ""),
                    author=str(row.get("author") or ""),
                    ident=ident, source=str(row.get("repo") or ""),
                    warn=True,
                    checksum=str(row.get("sha256") or ""),
                    tag=str(row.get("tag") or ""),
                    replace=package.installed(tools_dir(), ident))


def package_details(what) -> dict:
    """Details for a .tool file, or for a catalogue entry by id."""
    if isinstance(what, dict):
        path = str(what.get("file") or "")
        if path:
            return file_details(path)
        return catalog_details(what)
    return file_details(str(what or ""))


def install_package(path: str, expected_id: str = "",
                    confirm: bool = False) -> dict:
    """Unpacks a package, refusing to overwrite a tool without confirmation.

    The tool lands in ``tools/<id>/.`` only: an installed tool is never
    recorded in ``own_tools``. A package that turns out not to start a
    tool is removed again so nothing half-installed stays behind.
    """
    ok, message, manifest_data = package.check(path)
    if not ok:
        return {"ok": False, "message": message}
    ident = str(manifest_data.get("id", "")).strip()
    if expected_id and ident != str(expected_id):
        return {"ok": False, "message": "id_mismatch", "expected": expected_id}
    if package.installed(tools_dir(), ident) and not confirm:
        return {"ok": False, "message": "already_installed", "id": ident,
                "name": str(manifest_data.get("name", ident)),
                "version": str(manifest_data.get("version", "")),
                "replace": True}

    result = package.install(path, tools_dir())
    if not result.get("ok"):
        return dict(result)
    where = result.get("path") or ""
    registered = _register(where)
    if registered is not True:
        if where and _is_installed(where):
            shutil.rmtree(where, ignore_errors=True)
        return {"ok": False, "message": registered, "path": where}
    cfg = Settings.load()
    cfg.toggle_tool(ident, True)
    cfg.save()
    out = dict(result)
    out["tools"] = _reload()["tools"]
    return out


def _register(where: str):
    """After an unpack: check the tool starts and stays out of own_tools.

    Returns True when the folder holds a tool, False when it is outside
    tools_dir and refused, or the error code for a folder that is not.
    """
    cfg = Settings.load()
    message = cfg.tool_add(where)
    if message not in ("ok", "already_installed"):
        return message
    if message == "ok" and _is_installed(where):
        cfg.tool_remove(where)
    cfg.save()
    return True


def catalog_rows(refresh: bool = False) -> tuple[bool, str, list[dict]]:
    """The catalogue online first, else the copy kept on disk."""
    from .commands.shared import _catalog_rows

    return _catalog_rows(refresh=refresh)


def installed_version(ident: str, cfg=None) -> str:
    cfg = cfg or Settings.load()
    entry = next((e for e in own_entries(cfg)
                  if entry_id(e) == ident), None)
    if entry is None:
        return ""
    return str(manifest(str(entry.get("path") or "")).get("version") or "")


def mark_installed(rows: list[dict]) -> list[dict]:
    """Flags what is installed right now; a row at another version can update."""
    present = {tool.get("id"): tool for tool in read_state()["tools"]}
    for row in rows:
        tool = present.get(row["id"])
        row["installed"] = tool is not None
        row["update"] = bool(tool and row.get("version")
                             and tool.get("version")
                             and str(tool.get("version")) != row["version"])
    return rows


def catalog_read() -> dict:
    ok, message, rows = catalog_rows()
    return {"ok": ok, "message": message, "entries": mark_installed(rows)}


def catalog_install(ident: str, confirm: bool = False) -> dict:
    """Installs a catalogue entry; replacing an installed tool needs confirm."""
    ok, message, rows = catalog_rows()
    if not ok:
        return {"ok": False, "message": message, "entries": []}

    entry = next((row for row in rows if row["id"] == ident), None)
    if entry is None:
        return {"ok": False, "message": "unknown_tool", "entries": rows}

    folder = tempfile.mkdtemp(prefix="scrinium_catalog_")
    path = os.path.join(folder, entry["asset"])
    try:
        ok, message = catalog.download(entry, path)
        if not ok:
            return {"ok": False, "message": message, "entries": rows}
        result = install_package(path, expected_id=entry["id"],
                                 confirm=bool(confirm))
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    result["entries"] = mark_installed(rows)
    return result


def update_tool(ident: str) -> dict:
    """Updates one installed tool to the catalogue version and names old -> new."""
    old = installed_version(ident)
    result = catalog_install(ident, confirm=True)
    result["id"] = ident
    result["old"] = old
    if result.get("ok"):
        result["new"] = str(result.get("version") or "")
        result["text"] = texts.say("settings.catalog_updated", id=ident,
                                   old=old or "?", new=result["new"] or "?")
    return result


def update_check(force: bool = True) -> dict:
    """Asks GitHub for a newer release and describes it in the current language."""
    from . import updater

    cfg = Settings.load()
    info = dict(updater.check_for_update(settings_mod.config_dir(),
                                         force=bool(force)))
    info["ok"] = not bool(info.get("error"))
    info["message"] = updater.describe(info, cfg.language)
    return info


def update_install() -> dict:
    """Installs the newer release: git pull, Windows setup or the venv wheel."""
    from . import updater

    cfg = Settings.load()
    info = dict(updater.check_for_update(settings_mod.config_dir(),
                                         force=True))
    lang = cfg.language
    result = {"ok": False, "status": "error", "restart": False,
              "message": updater.describe(info, lang), "info": info}
    if info.get("error"):
        return result
    if not info.get("available"):
        result.update(ok=True, status="current")
        return result
    root = updater.source_root()
    if root:
        ok, line = updater.pull_source(root)
        result.update(ok=ok, status="pulled" if ok else "pull_failed",
                      restart=ok, path=root, message=line)
        return result
    if os.name == "nt":
        from .installer import current_install_dir

        applied = updater.apply_update(info, current_install_dir())
    else:
        applied = updater.apply_wheel_update(info, settings_mod.config_dir())
    ok = bool(applied.get("ok"))
    result.update(ok=ok, status="installed" if ok else "install_failed",
                  restart=ok, path=applied.get("path", ""),
                  message=applied.get("error") or applied.get("path") or "")
    return result
