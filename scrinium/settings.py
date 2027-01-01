
from __future__ import annotations

import ast
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field

CONFIG_NAME = "config.json"
GUI_MODES = ("modern", "legacy")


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


def tools_dir() -> str:
    folder = os.path.join(config_dir(), "tools")
    os.makedirs(folder, exist_ok=True)
    return folder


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

        for entry in self.own_tools:
            if os.path.normcase(os.path.abspath(entry["path"])) == \
               os.path.normcase(path):
                return "already_installed"

        name = os.path.basename(path.rstrip("\\/")).lstrip("_")
        self.own_tools.append({"path": path, "name": name,
                                      "source": "user"})
        return "ok"

    def tool_remove(self, path: str) -> bool:
        path = os.path.abspath(str(path or "").strip())
        before = len(self.own_tools)
        self.own_tools = [e for e in self.own_tools
                                 if os.path.normcase(
                                     os.path.abspath(e["path"]))
                                 != os.path.normcase(path)]
        return len(self.own_tools) != before

    def save(self) -> str:
        data: dict = {}
        try:
            with open(config_path(), "r", encoding="utf-8") as fh:
                old = json.load(fh)
            if isinstance(old, dict):
                data = old
        except (OSError, ValueError):
            data = {}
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
        except (OSError, ValueError):
            return cfg

        if not isinstance(data, dict):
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
        return cfg
