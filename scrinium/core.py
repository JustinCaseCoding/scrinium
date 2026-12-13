
from __future__ import annotations

import importlib.util
import os
import sys
import traceback
from dataclasses import dataclass, field
from typing import Any

REQUIRED = ("__init__.py",)


def base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tools_dir() -> str:
    candidates = []
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        if bundle:
            candidates.append(os.path.join(bundle, "tools"))
        candidates.append(os.path.join(os.path.dirname(sys.executable),
                                       "tools"))
    candidates.append(os.path.join(base_dir(), "tools"))

    for path in candidates:
        if os.path.isdir(path):
            return path

    os.makedirs(candidates[-1], exist_ok=True)
    return candidates[-1]


@dataclass
class Tool:

    folder: str
    name: str
    module: Any = None
    beta: bool = False
    error: str = ""

    @property
    def path(self) -> str:
        if self.folder not in sys.path:
            sys.path.insert(0, self.folder)
        return self.folder

    @property
    def id(self) -> str:
        return os.path.basename(self.folder).lstrip("_")

    def check(self) -> tuple[bool, str]:
        if self.error:
            return False, self.error
        check_fn = getattr(self.module, "check", None)
        if not callable(check_fn):
            return True, ""
        try:
            result = check_fn()
        except Exception:
            return False, "check() ist abgestuerzt"
        if isinstance(result, tuple) and len(result) == 2:
            return bool(result[0]), str(result[1])
        return bool(result), ""

    def start(self) -> dict:
        if self.error:
            return _result("Kann nicht starten: " + self.error, error=True)

        start = getattr(self.module, "start", None) or getattr(self.module, "starte", None)
        if not callable(start):
            return _result(
                f"'{self.name}' hat keine start()-Funktion.", error=True)

        try:
            raw = start()
        except Exception:
            self.error = traceback.format_exc(limit=2).strip().splitlines()[-1]
            return _result(f"'{self.name}' ist abgestuerzt: {self.error}",
                           error=True)

        if not isinstance(raw, dict):
            return _result(
                f"'{self.name}' hat das falsche Format zurueckgegeben.", error=True)
        return _normalize(raw)


def _result(text: str, actions=None, data=None, error: bool = False) -> dict:
    return {"text": text, "actions": list(actions or []),
            "data": dict(data or {}), "error": error}


def _normalize(raw: dict) -> dict:
    text = raw.get("text")
    if not isinstance(text, str) or not text.strip():
        return _result("Tool hat keinen Text zurueckgegeben.", error=True)

    actions = raw.get("actions") or []
    if not isinstance(actions, (list, tuple)):
        actions = []

    clean_actions = []
    for a in actions:
        if isinstance(a, (str, bytes)):
            continue
        try:
            label, key = a[0], a[1]
        except (TypeError, IndexError, KeyError):
            continue
        clean_actions.append((str(label), key))

    data = raw.get("data")
    return _result(text, clean_actions,
                   data if isinstance(data, dict) else {},
                   bool(raw.get("error", raw.get("fehler", False))))


def _load(folder: str) -> Tool:
    init = os.path.join(folder, "__init__.py")
    tool = Tool(folder=os.path.basename(folder),
                name=os.path.basename(folder))

    try:
        spec = importlib.util.spec_from_file_location(
            f"scrinium_tool_{tool.id}", init,
            submodule_search_locations=[folder])
        if spec is None or spec.loader is None:
            tool.error = "kein Python-Modul"
            return tool
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    except Exception:
        tool.error = traceback.format_exc(limit=1).strip().splitlines()[-1]
        return tool

    tool.module = module
    tool.name = str(getattr(module, "NAME", tool.id))
    tool.beta = bool(getattr(module, "BETA", False))
    return tool


def find_tools(folder: str | None = None) -> list[Tool]:
    explicit = folder is not None
    found = _find_in(folder or tools_dir())

    if explicit:
        found.sort(key=lambda t: t.name.lower())
        return found

    from .settings import Settings

    try:
        cfg = Settings.load()
    except Exception:
        cfg = None

    if cfg is not None:
        seen = {os.path.normcase(t.folder) for t in found}
        for entry in cfg.own_tools:
            path = entry.get("path") if isinstance(entry, dict) else None
            if not path or not os.path.isdir(path):
                continue
            if os.path.normcase(os.path.abspath(path)) in seen:
                continue
            found.append(_load(path))
            seen.add(os.path.normcase(os.path.abspath(path)))

    # one id, one entry: own_tools are appended last, so they win
    by_id: dict[str, Tool] = {}
    for tool in found:
        by_id[tool.id] = tool
    found = list(by_id.values())

    found.sort(key=lambda t: t.name.lower())
    return found


def _find_in(base: str) -> list[Tool]:
    found: list[Tool] = []

    try:
        entries = sorted(os.listdir(base))
    except OSError:
        return found

    for entry in entries:
        path = os.path.join(base, entry)
        if not os.path.isdir(path):
            continue
        if entry.startswith((".", "__")):
            continue
        if not os.path.isfile(os.path.join(path, REQUIRED[0])):
            continue
        found.append(_load(path))

    return found


def reload_tools() -> list[Tool]:
    for name in [n for n in sys.modules if n.startswith("scrinium_tool_")]:
        del sys.modules[name]
    return find_tools()


def tool_names() -> list[str]:
    return [t.name for t in find_tools()]


if __name__ == "__main__":
    print(f"Tools in {tools_dir()}:")
    for t in find_tools():
        state = "bereit" if t.check()[0] else f"blockiert: {t.check()[1]}"
        print(f"  {'[beta]' if t.beta else '      '} {t.name:<26} {state}")
    if not find_tools():
        print("  (keine)")
