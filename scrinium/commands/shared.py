"""Small helpers shared by the console subcommands."""

from __future__ import annotations

import json
import os
from .. import catalog
from .. import settings as settings_mod
from .. import categories as cat_mod


EDITABLE = {
    "language": str,
    "theme": str,
    "downloads_folder": str,
    "downloads_interval": int,
    "downloads_on_new_files": bool,
    "downloads_min_age": int,
    "downloads_auto_apply": bool,
}

THEMES = ("system", "dark", "light")

LANGUAGE_WORDS = {
    "de": "de", "german": "de", "deutsch": "de",
    "en": "en", "english": "en", "englisch": "en",
}

OWN_COMMAND = {
    "rules": "scrinium rules",
    "own_tools": "scrinium catalog install",
    "tools_enabled": "scrinium catalog enable",
}

TRUE_WORDS = ("1", "true", "on", "yes")
FALSE_WORDS = ("0", "false", "off", "no")


_FIELD_ALIAS = {
    "lang": "language",
    "folder": "downloads_folder",
    "min-age": "downloads_min_age",
    "min_age": "downloads_min_age",
    "interval": "downloads_interval",
    "auto": "downloads_auto_apply",
    "on-new": "downloads_on_new_files",
}


def _coerce(kind, value: str):
    if kind is int:
        return int(str(value).strip())
    if kind is bool:
        word = str(value).strip().lower()
        if word in TRUE_WORDS:
            return True
        if word in FALSE_WORDS:
            return False
        raise ValueError(value)
    return str(value).strip()


def _summary(cfg) -> dict:
    return {
        "language": cfg.language,
        "theme": cfg.theme,
        "downloads_folder": cfg.downloads_folder,
        "downloads_interval": cfg.downloads_interval,
        "downloads_on_new_files": cfg.downloads_on_new_files,
        "downloads_min_age": cfg.downloads_min_age,
        "downloads_auto_apply": cfg.downloads_auto_apply,
        "rules": list(cfg.rules),
        "tools": [
            {
                "id": _tool_id(entry),
                "name": entry.get("name", ""),
                "source": entry.get("source", "user"),
                "enabled": cfg.tool_is_enabled(_tool_id(entry)),
                "path": entry.get("path", ""),
            }
            for entry in cfg.own_tools
        ],
    }


def _tool_id(entry: dict) -> str:
    name = str(entry.get("name") or "").strip()
    if name:
        return name
    return os.path.basename(str(entry.get("path") or ""))


def _valid_targets() -> list[str]:
    return [cat.key for cat in cat_mod.CATEGORIES] + ["!skip"]


def _tools_base() -> str:
    return os.path.join(settings_mod.config_dir(), "tools")


def _cache_dir() -> str:
    path = os.path.join(settings_mod.config_dir(), "cache")
    os.makedirs(path, exist_ok=True)
    return path


def _own_version(source: str) -> str:
    try:
        with open(os.path.join(source, "tool.json"), encoding="utf-8") as fh:
            return str(json.load(fh).get("version") or "1.0.0")
    except (OSError, ValueError):
        return "1.0.0"


def _find_tool(cfg, target: str):
    wanted = str(target or "").strip().lower()
    for entry in cfg.own_tools:
        if _tool_id(entry).lower() == wanted:
            return entry
        if os.path.basename(str(entry.get("path") or "")).lower() == wanted:
            return entry
    return None


def _resolve_installed(cfg, target: str, rows=None):
    """An installed tool, named by id or by its repo name."""
    entry = _find_tool(cfg, target)
    if entry is not None:
        return entry
    if rows is None:
        ok, _message, loaded = _catalog_rows()
        if not ok:
            return None
        rows = loaded
    row = catalog.find(rows, target)
    return _find_tool(cfg, str(row.get("id"))) if row else None


def _orphan_folder(target: str, rows=None) -> str:
    """A tool folder that stayed on disk after the tool was unregistered."""
    base = _tools_base()
    wanted = {str(target or "").strip().casefold()}
    if rows:
        row = catalog.find(rows, target)
        if row is not None:
            wanted.add(str(row.get("id") or "").strip().casefold())
    wanted.discard("")
    try:
        for name in os.listdir(base):
            path = os.path.join(base, name)
            if name.casefold() in wanted and os.path.isdir(path):
                return path
    except OSError:
        pass
    return ""


def _rows(rows: list[dict], cfg) -> list[dict]:
    """Catalogue entries merged with what is installed right now."""
    present = {_tool_id(entry): entry for entry in cfg.own_tools}
    result = []
    seen = set()
    for row in rows:
        tool_id = str(row.get("id") or "")
        seen.add(tool_id)
        entry = present.get(tool_id)
        result.append({
            "id": tool_id,
            "version": _own_version(str(entry.get("path") or "")) if entry
                       else str(row.get("version") or ""),
            "name": str(row.get("name") or ""),
            "installed": entry is not None,
            "enabled": bool(entry) and cfg.tool_is_enabled(tool_id),
            "local": bool(entry),
        })
    for tool_id, entry in present.items():
        if tool_id in seen:
            continue
        result.append({
            "id": tool_id,
            "version": _own_version(str(entry.get("path") or "")),
            "name": str(entry.get("name") or ""),
            "installed": True,
            "enabled": cfg.tool_is_enabled(tool_id),
            "local": True,
        })
    return result


def _saved_rows(path: str) -> list[dict] | None:
    """The catalogue copy kept on disk, when it is readable."""
    try:
        with open(path, encoding="utf-8") as fh:
            saved = json.load(fh)
    except (OSError, ValueError):
        return None
    rows = saved.get("tools") if isinstance(saved, dict) else saved
    return rows if isinstance(rows, list) else None


def _catalog_rows(refresh: bool = False) -> tuple[bool, str, list[dict]]:
    """Read the catalogue, from the local copy first so it works offline."""
    path = os.path.join(_cache_dir(), "catalog.json")
    if not refresh:
        saved = _saved_rows(path)
        if saved is not None:
            return True, "disk", saved
    try:
        ok, message, rows = catalog.load()
    except Exception as exc:  # noqa: BLE001 - offline is a normal state
        ok, message, rows = False, str(exc), []
    if not ok:
        saved = _saved_rows(path)
        if saved is not None:
            return True, "cache", saved
        return False, message, []
    try:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"tools": rows}, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    except OSError:
        pass
    return True, "online", rows


def _cached_package(tool_id: str, version: str = "") -> str:
    """A package kept on disk, so installing works without the network."""
    if not tool_id:
        return ""
    folder = _cache_dir()
    names = [f"{tool_id}-{version}.tool", f"{tool_id}.tool"] if version \
        else [f"{tool_id}.tool"]
    for name in names:
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return path
    for name in sorted(os.listdir(folder)):
        if name.endswith(".tool") and name.rsplit("-", 1)[0] == tool_id:
            return os.path.join(folder, name)
    return ""


def _size(path: str) -> str:
    try:
        return f"{os.path.getsize(path) / 1024:.0f} KiB"
    except OSError:
        return ""


def _one_line(text: str) -> str:
    return " ".join(str(text).split())
