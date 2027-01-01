
from __future__ import annotations

import importlib.util
import json
import logging
import os
import re
import sys
import traceback
from dataclasses import dataclass, field

from . import i18n
from typing import Any

REQUIRED = ("__init__.py",)
PREFIX = "scrinium_tool_"
ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")
LOG = logging.getLogger(__name__)

# folder -> (stamp, module, error, name, beta); reloadable state only per session
_CACHE: dict[str, tuple] = {}


def base_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tools_dir() -> str:
    from .settings import tools_dir as settings_tools_dir

    return settings_tools_dir()


@dataclass
class Tool:

    folder: str
    name: str
    module: Any = None
    beta: bool = False
    error: str = ""
    ident: str = ""

    @property
    def id(self) -> str:
        return self.ident or tool_id(self.folder)

    def check(self) -> tuple[bool, str]:
        if self.error:
            return False, self.error
        check_fn = getattr(self.module, "check", None)
        if not callable(check_fn):
            return True, ""
        try:
            result = check_fn()
        except Exception as exc:
            LOG.exception("tool %s crashed in check()", self.id)
            return False, i18n.t("error.check_crashed", msg=exc)
        if isinstance(result, tuple) and len(result) == 2:
            return bool(result[0]), str(result[1])
        return bool(result), ""

    def start(self) -> dict:
        if self.error:
            return _result(i18n.t("error.cannot_start", msg=self.error),
                           error=True)

        start = getattr(self.module, "start", None)
        if not callable(start):
            return _result(
                i18n.t("error.no_start_fn", name=self.name), error=True)

        try:
            raw = start()
        except Exception:
            # report only: a crash must not stick to the cached tool
            LOG.exception("tool %s crashed", self.id)
            trace = traceback.format_exc()
            crash = trace.strip().splitlines()[-1]
            return _result(i18n.t("error.crashed", name=self.name,
                                  msg=crash), error=True, trace=trace)

        if not isinstance(raw, dict):
            return _result(i18n.t("error.bad_format", name=self.name),
                           error=True)
        return _normalize(raw)


def _result(text: str, actions=None, data=None, error: bool = False,
            trace: str = "") -> dict:
    out = {"text": text, "actions": list(actions or []),
           "data": dict(data or {}), "error": error}
    if trace:
        out["trace"] = trace
    return out


def _normalize(raw: dict) -> dict:
    text = raw.get("text")
    if not isinstance(text, str) or not text.strip():
        return _result(i18n.t("error.no_text"), error=True)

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
                   bool(raw.get("error", False)))


def _stamp(folder: str) -> tuple:
    """Newest mtime of the tool's own files: an edit or install moves it.

    Bytecode caches are skipped, and so is the folder mtime itself: the
    first import would otherwise bump it by creating __pycache__ and
    reload the module right away.
    """
    newest = 0.0
    for root, dirs, files in os.walk(folder):
        if "__pycache__" in dirs:
            dirs.remove("__pycache__")
        for name in files:
            if name.endswith((".pyc", ".pyo")):
                continue
            try:
                newest = max(newest, os.path.getmtime(os.path.join(root, name)))
            except OSError:
                continue
    return (newest,)


def tool_id(folder: str) -> str:
    return os.path.basename(os.path.abspath(folder)).lstrip("_")


def valid_id(value) -> str:
    """The manifest id when it is a plain lowercase id, else an empty string."""
    word = value.strip() if isinstance(value, str) else ""
    return word if ID_RE.fullmatch(word) else ""


def manifest_id(folder: str) -> str:
    """The tool id: the validated ``tool.json`` id, else the folder name.

    ``tool.json`` is the one source; a folder copied by hand without a
    manifest (or with an unusable id) keeps falling back to its own name.
    """
    return valid_id(_manifest(folder).get("id")) or tool_id(folder)


def _manifest(folder: str) -> dict:
    try:
        with open(os.path.join(folder, "tool.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _restore(tool: Tool, entry: tuple) -> Tool:
    _stamp_value, module, error, name, beta = entry
    tool.module = module
    tool.error = error
    tool.name = name
    tool.beta = beta
    return tool


def _load(folder: str) -> Tool:
    folder = os.path.abspath(folder)
    ident = manifest_id(folder)
    tool = Tool(folder=folder, name=ident, ident=ident)
    try:
        stamp = _stamp(folder)
    except OSError:
        # vanished while reading: do not import and do not cache
        tool.ident = ident
        tool.error = i18n.t("error.no_python_module")
        return tool

    cached = _CACHE.get(folder)
    if cached is not None and cached[0] == stamp:
        return _restore(tool, cached)

    init = os.path.join(folder, REQUIRED[0])
    module_name = f"{PREFIX}{ident}"
    # drop the previous copy and its submodules first: else a stale
    # logic/rules would satisfy the fresh import from sys.modules
    _forget(folder)
    _drop_bytecode(folder)
    module = None
    error = ""
    try:
        spec = importlib.util.spec_from_file_location(
            module_name, init, submodule_search_locations=[folder])
        if spec is None or spec.loader is None:
            error = i18n.t("error.no_python_module")
        else:
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
    except Exception:
        LOG.exception("tool %s did not load", ident)
        _drop_submodules(module_name)
        module = None
        error = traceback.format_exc(limit=1).strip().splitlines()[-1]

    if module is not None:
        name = str(getattr(module, "NAME", ident))
        beta = bool(getattr(module, "BETA", False))
    else:
        name = _manifest_name(folder, ident)
        beta = False

    entry = (stamp, module, error, name, beta)
    _CACHE[folder] = entry
    return _restore(tool, entry)


def _manifest_name(folder: str, ident: str) -> str:
    label = _manifest(folder).get("name")
    if isinstance(label, str) and label.strip():
        return label
    return ident


def _drop_submodules(module_name: str) -> None:
    """Drop a module and the submodules it imported from its own folder."""
    for name in [n for n in sys.modules
                 if n == module_name or n.startswith(module_name + ".")]:
        sys.modules.pop(name, None)


def _forget(folder: str) -> None:
    folder = os.path.abspath(folder)
    _CACHE.pop(folder, None)
    _drop_submodules(f"{PREFIX}{tool_id(folder)}")
    _drop_submodules(f"{PREFIX}{manifest_id(folder)}")


def _drop_bytecode(folder: str) -> None:
    """Remove the tool's __pycache__: a same-second edit keeps the old .pyc."""
    for root, dirs, _files in os.walk(folder):
        if "__pycache__" not in dirs:
            continue
        dirs.remove("__pycache__")
        cache = os.path.join(root, "__pycache__")
        for name in os.listdir(cache):
            if name.endswith((".pyc", ".pyo")):
                try:
                    os.remove(os.path.join(cache, name))
                except OSError:
                    continue


def _setting_enabled(ident: str) -> bool:
    return _enabled_map().get(ident, True) is not False


def find_tools(folder: str | None = None, load_disabled: bool = False) -> list[Tool]:
    """The installed tools. Switched-off tools are listed but not imported."""
    explicit = folder is not None
    base = folder or tools_dir()
    found = _scan(base, load_disabled)
    if not explicit:
        found += _configured(found, load_disabled)
    # one id, one entry: own_tools are appended last, so they win
    by_id: dict[str, Tool] = {}
    for tool in found:
        by_id[tool.id] = tool
    found = list(by_id.values())
    if not explicit:
        gone = _removed()
        if gone:
            found = [t for t in found if t.id not in gone]
    found.sort(key=lambda t: t.name.lower())
    return found


def _removed() -> set:
    """Ids the user uninstalled; a kept folder of that name stays hidden."""
    try:
        from .settings import removed_tools

        return removed_tools()
    except Exception:
        return set()


def _enabled_map() -> dict:
    from .settings import Settings

    try:
        return dict(Settings.load().tools_enabled)
    except Exception:
        return {}


def _listed(folder: str, ident: str) -> Tool:
    """A tool somebody switched off: listed from tool.json, never imported."""
    folder = os.path.abspath(folder)
    ident = manifest_id(folder)
    tool = Tool(folder=folder, name=ident, ident=ident)
    manifest = _manifest(folder)
    tool.name = _manifest_name(folder, ident)
    tool.beta = bool(manifest.get("beta", False))
    # a switched-off tool holds no module: drop a copy loaded before
    if folder in _CACHE or f"{PREFIX}{ident}" in sys.modules:
        _forget(folder)
    return tool


def _scan(base: str, load_disabled: bool = False) -> list[Tool]:
    found: list[Tool] = []
    try:
        entries = sorted(os.listdir(base))
    except OSError:
        return found

    switched = _enabled_map()
    for entry in entries:
        path = os.path.join(base, entry)
        if not os.path.isdir(path):
            continue
        if entry.startswith((".", "__")) or entry.endswith(".old"):
            continue
        if not os.path.isfile(os.path.join(path, REQUIRED[0])):
            continue
        ident = manifest_id(path)
        if switched.get(ident) is False:
            found.append(_wanted(path, ident, load_disabled))
            continue
        found.append(_load(path))
    return found


def _wanted(path: str, ident: str, load_disabled: bool) -> Tool:
    if load_disabled:
        return _load(path)
    return _listed(path, ident)


def _configured(found: list[Tool], load_disabled: bool = False) -> list[Tool]:
    """Tools added by hand from somewhere outside the tools folder."""
    from .settings import Settings

    try:
        cfg = Settings.load()
    except Exception:
        return []

    seen = {os.path.normcase(t.folder) for t in found}
    extra: list[Tool] = []
    for entry in cfg.own_tools:
        path = entry.get("path") if isinstance(entry, dict) else None
        if not path or not os.path.isdir(path):
            continue
        path = os.path.abspath(path)
        if os.path.normcase(path) in seen:
            continue
        seen.add(os.path.normcase(path))
        ident = manifest_id(path)
        if cfg.tool_is_enabled(ident):
            extra.append(_load(path))
        else:
            extra.append(_wanted(path, ident, load_disabled))
    return extra


def enabled(tool: Tool) -> bool:
    """The switch as saved right now; a tool found in a folder is on."""
    return _setting_enabled(tool.id)


def reload_tools() -> list[Tool]:
    for folder in list(_CACHE):
        _forget(folder)
    for name in [n for n in sys.modules if n.startswith(PREFIX)]:
        sys.modules.pop(name, None)
    return find_tools()


def tool_names() -> list[str]:
    return [t.name for t in find_tools()]


if __name__ == "__main__":
    print(i18n.t("core.list_head", dir=tools_dir()))
    listed = find_tools()
    for tool in listed:
        ok, reason = tool.check()
        state = i18n.t("core.ready") if ok else i18n.t("core.blocked", msg=reason)
        mark = "[beta]" if tool.beta else "      "
        print(f"  {mark} {tool.name:<26} {state}")
    if not listed:
        print(i18n.t("core.none"))
