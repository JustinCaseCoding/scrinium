
from __future__ import annotations

import ast
import json
import logging
import os
import shutil
import tempfile
from dataclasses import asdict, dataclass, field

CONFIG_NAME = "config.json"
BROKEN_NAME = CONFIG_NAME + ".broken"
GUI_MODES = ("modern", "legacy")
THEMES = ("system", "dark", "light")
CONSOLE_ON_START = ("on", "off", "last")
TOOLCFG_SUFFIX = ".toolcfg"
TOOLCFG_KIND = "scrinium.toolcfg"

log = logging.getLogger(__name__)


def config_dir() -> str:
    import sys

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        folder = os.path.join(xdg, "scrinium")
    elif os.environ.get("APPDATA"):
        folder = os.path.join(os.environ["APPDATA"], "Scrinium")
    elif os.name == "nt":
        folder = os.path.join(os.path.expanduser("~"), "Scrinium")
    elif sys.platform == "darwin":
        folder = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Scrinium")
    else:
        folder = os.path.join(os.path.expanduser("~"), ".config", "scrinium")
    os.makedirs(folder, exist_ok=True)
    return folder


def config_path() -> str:
    return os.path.join(config_dir(), CONFIG_NAME)


def broken_path() -> str:
    return os.path.join(config_dir(), BROKEN_NAME)


def tools_dir() -> str:
    folder = os.path.join(config_dir(), "tools")
    os.makedirs(folder, exist_ok=True)
    return folder


def _keep_broken(reason: str) -> str:
    """Move an unreadable config to ``.broken`` so the next save keeps it."""
    target = config_path()
    if not os.path.exists(target):
        return ""
    parked = broken_path()
    try:
        os.replace(target, parked)
    except OSError as exc:
        log.error("config: could not move %s to %s: %s", target, parked, exc)
        return ""
    log.error("config: %s is unusable (%s); kept as %s", target, reason, parked)
    return parked


def _entry_path(entry) -> str:
    if not isinstance(entry, dict):
        return ""
    return str(entry.get("path") or "").strip()


def _same_path(entry, wanted: str) -> bool:
    path = _entry_path(entry)
    if not path:
        return False
    return os.path.normcase(os.path.abspath(path)) == wanted


def _starts_a_tool(source: str) -> bool:
    """True when ``source`` binds a callable to ``start``, by def or alias."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return False

    def _bound(node: ast.AST) -> bool:
        if isinstance(node, ast.FunctionDef) and node.name == "start":
            return True
        if isinstance(node, ast.Assign):
            return any(isinstance(t, ast.Name) and t.id == "start"
                       for t in node.targets)
        return False

    return any(_bound(node) for node in tree.body)


@dataclass
class Settings:

    language: str = "en"

    theme: str = "system"

    accent: str = ""

    gui: str = "modern"

    dry_run: bool = False

    console_on_start: str = "last"

    console_width: int = 0

    console_collapsed: bool = False

    simple_view: bool = False

    tools_enabled: dict = field(default_factory=dict)

    own_tools: list = field(default_factory=list)

    @classmethod
    def default(cls) -> "Settings":
        return cls()

    def tool_is_enabled(self, wid: str) -> bool:
        return bool(self.tools_enabled.get(wid, True))

    def toggle_tool(self, wid: str, on: bool) -> None:
        self.tools_enabled[wid] = on

    def tool_add(self, path: str) -> str:
        path = str(path or "").strip()
        if not path:
            return "missing_folder"
        path = os.path.abspath(path)
        if not os.path.isdir(path):
            return "missing_folder"
        init = os.path.join(path, "__init__.py")
        if not os.path.isfile(init):
            return "no_tool"

        try:
            with open(init, "r", encoding="utf-8") as fh:
                source = fh.read()
        except OSError:
            return "unreadable"

        if not _starts_a_tool(source):
            return "no_tool"

        wanted = os.path.normcase(path)
        for entry in self.own_tools:
            if _same_path(entry, wanted):
                return "already_installed"
        name = os.path.basename(path.rstrip("\\/")).lstrip("_")
        self.own_tools.append({"path": path, "name": name,
                                      "source": "user"})
        remove_entry(name)
        return "ok"

    def tool_remove(self, path: str) -> bool:
        path = os.path.normcase(os.path.abspath(str(path or "").strip()))
        before = len(self.own_tools)
        self.own_tools = [e for e in self.own_tools
                                 if not _same_path(e, path)]
        return len(self.own_tools) != before

    def save(self) -> str:
        data: dict = {}
        try:
            with open(config_path(), "r", encoding="utf-8") as fh:
                old = json.load(fh)
        except FileNotFoundError:
            old = None
        except (OSError, ValueError) as exc:
            log.error("config: %s is unreadable (%s); not merged on save",
                      config_path(), exc)
            old = None
        if isinstance(old, dict):
            data = old
        data.update(asdict(self))
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"

        target = config_path()
        fd, tmp = tempfile.mkstemp(prefix=".scrinium_", dir=os.path.dirname(target))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            os.replace(tmp, target)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return target

    @classmethod
    def load(cls) -> "Settings":
        cfg = cls.default()
        try:
            with open(config_path(), "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except FileNotFoundError:
            return cfg
        except (OSError, ValueError) as exc:
            _keep_broken(str(exc))
            return cfg

        if not isinstance(data, dict):
            _keep_broken("not a json object")
            return cfg

        for name in cfg.__dataclass_fields__:
            if name in data:
                value = data[name]
                current = getattr(cfg, name)
                if isinstance(current, bool):
                    if isinstance(value, bool):
                        setattr(cfg, name, value)
                elif isinstance(current, int):
                    try:
                        setattr(cfg, name, int(value))
                    except (TypeError, ValueError):
                        pass
                elif isinstance(current, dict):
                    if isinstance(value, dict):
                        setattr(cfg, name, value)
                elif isinstance(current, list):
                    if isinstance(value, list):
                        setattr(cfg, name, value)
                elif isinstance(current, str):
                    if isinstance(value, str):
                        setattr(cfg, name, value)
        if cfg.gui not in GUI_MODES:
            cfg.gui = "modern"
        if cfg.theme not in THEMES:
            cfg.theme = "system"
        if cfg.console_on_start not in CONSOLE_ON_START:
            cfg.console_on_start = "last"
        cfg.console_width = max(0, min(1200, int(cfg.console_width or 0)))
        return cfg


def removed_tools() -> set:
    """Tool ids uninstalled on purpose, so a kept folder stays hidden."""
    try:
        with open(config_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return set()
    rows = data.get("tools_removed") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return set()
    return {str(row) for row in rows if isinstance(row, str) and row}


def _removed_now(ident: str) -> None:
    """Record that the folder may stay on disk but is no longer a tool."""
    if not ident:
        return
    if ident in removed_tools():
        return
    try:
        with open(config_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    rows = data.get("tools_removed")
    rows = [str(row) for row in rows if isinstance(row, str)] \
        if isinstance(rows, list) else []
    if ident not in rows:
        rows.append(ident)
    data["tools_removed"] = rows
    try:
        from . import util

        util.atomic_write_json(config_path(), data)
    except OSError:
        pass


def _keep_hidden(ident: str, target: str) -> bool:
    """True when the folder stays on disk and must not show up as a tool."""
    if not ident or not os.path.isdir(target):
        return False
    from . import util

    return util.is_inside(target, tools_dir())


def uninstall_tool(path: str, tool_id: str, purge: bool) -> dict:
    """Take a tool out of the settings; :func:`apply_delete` removes files.

    Both the console and the window go through here, so they agree on
    what stays on disk and what the window sees afterwards.
    """
    cfg = Settings.load()
    target = os.path.abspath(str(path or "").strip()) if path else ""
    listed = cfg.tool_remove(target) if target else False
    enabled = False
    folder_name = os.path.basename(target).lstrip("_") if target else ""
    for name in (tool_id, folder_name):
        if name and name in cfg.tools_enabled:
            cfg.tools_enabled.pop(name, None)
            enabled = True
    cfg.save()
    ident = tool_id or folder_name
    if target and os.path.isdir(target) and _keep_hidden(ident, target):
        _removed_now(ident)
    return {
        "id": ident,
        "path": target,
        "listed": listed,
        "enabled": enabled,
        "own_tools": cfg.own_tools,
    }


def apply_delete(plan: dict, purge: bool) -> bool:
    """Delete the folder of an installed tool, and only inside tools_dir."""
    if not purge:
        return False
    folder = str(plan.get("path") or "")
    if not folder or not os.path.isdir(folder):
        return False
    from . import util

    if not util.is_inside(folder, tools_dir()):
        return False
    if util.same_path(folder, tools_dir()):
        return False
    shutil.rmtree(folder, ignore_errors=True)
    return not os.path.isdir(folder)


def remove_entry(ident: str) -> None:
    """The tool is gone for good: stop hiding a folder of that name."""
    if not ident or ident not in removed_tools():
        return
    try:
        with open(config_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            return
    except (OSError, ValueError):
        return
    rows = data.get("tools_removed")
    if not isinstance(rows, list):
        return
    rows = [row for row in rows if row != ident]
    data["tools_removed"] = rows
    try:
        from . import util

        util.atomic_write_json(config_path(), data)
    except OSError:
        pass

