
from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field, asdict

CONFIG_NAME = "config.json"


def config_dir() -> str:
    import sys

    if os.environ.get("APPDATA"):
        folder = os.path.join(os.environ["APPDATA"], "Scrinium")
    elif os.name == "nt":
        folder = os.path.join(os.path.expanduser("~"), "Scrinium")
    elif sys.platform == "darwin":
        folder = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Scrinium")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
        folder = os.path.join(base, "scrinium")
    os.makedirs(folder, exist_ok=True)
    return folder


def config_path() -> str:
    return os.path.join(config_dir(), CONFIG_NAME)


@dataclass
class Settings:

    language: str = "en"

    theme: str = "system"

    tools_enabled: dict = field(default_factory=dict)

    downloads_folder: str = ""
    downloads_interval: int = 30
    downloads_on_new_files: bool = True
    downloads_min_age: int = 30

    downloads_auto_apply: bool = False

    rules: list = field(default_factory=list)

    own_tools: list = field(default_factory=list)

    @classmethod
    def default(cls) -> "Settings":
        e = cls()
        e.downloads_folder = _default_downloads()
        return e

    def tool_is_enabled(self, wid: str) -> bool:
        return bool(self.tools_enabled.get(wid, True))

    def toggle_tool(self, wid: str, on: bool) -> None:
        self.tools_enabled[wid] = on

    def rule_add(self, kind: str, value: str, target: str) -> dict | None:
        kind = str(kind or "").strip().lower()
        value = str(value or "").strip().lower()
        target = str(target or "").strip()

        if kind not in ("ext", "pattern"):
            return None
        if not value or not target:
            return None
        if kind == "ext" and not value.startswith("."):
            value = "." + value

        for r in self.rules:
            if r.get("kind") == kind and r.get("value") == value:
                return r

        rule = {"kind": kind, "value": value, "target": target}
        self.rules.append(rule)
        return rule

    def rule_remove(self, kind: str, value: str) -> bool:
        kind = str(kind or "").strip().lower()
        value = str(value or "").strip().lower()
        if kind == "ext" and not value.startswith("."):
            value = "." + value
        before = len(self.rules)
        self.rules = [r for r in self.rules
                               if not (r.get("kind") == kind
                                       and r.get("value") == value)]
        return len(self.rules) != before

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

        if not re.search(r"^\s*def\s+starte?\s*\(", source, re.M):
            return "no_tool"
        if not re.search(r"^\s*NAME\s*=", source, re.M):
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
        return cfg


def _default_downloads() -> str:
    try:
        import winreg

        key = (r"SOFTWARE\\Microsoft\\Windows\\CurrentVersion"
                      r"\\Explorer\\Shell Folders")
        downloads_id = "{374DE290-123F-4565-9164-39C4925E467B}"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            value, _ = winreg.QueryValueEx(k, downloads_id)
            if value and os.path.isdir(value):
                return value.replace("\\", "/")
    except Exception:
        pass

    candidate = os.path.join(os.path.expanduser("~"), "Downloads")
    if os.path.isdir(candidate):
        return candidate.replace("\\", "/")

    for var in ("OneDrive", "OneDriveConsumer"):
        base = os.environ.get(var)
        if base:
            candidate = os.path.join(base, "Downloads")
            if os.path.isdir(candidate):
                return candidate.replace("\\", "/")

    return candidate.replace("\\", "/")