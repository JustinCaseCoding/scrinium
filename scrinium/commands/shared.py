"""Small helpers shared by the console subcommands."""

from __future__ import annotations

import json
import os
from .. import catalog
from .. import settings as settings_mod


EDITABLE = {
    "language": str,
    "theme": str,
    "gui": str,
    "console_on_start": str,
    "console_width": int,
    "console_collapsed": bool,
    "simple_view": bool,
}

THEMES = ("system", "dark", "light")
GUIS = ("modern", "legacy")
CONSOLE_STARTS = ("on", "off", "last")

LANGUAGE_WORDS = {
    "de": "de", "german": "de", "deutsch": "de",
    "en": "en", "english": "en", "englisch": "en",
}

OWN_COMMAND = {
    "own_tools": "scrinium catalog install",
    "tools_enabled": "scrinium catalog enable",
}

TRUE_WORDS = ("1", "true", "on", "yes")
FALSE_WORDS = ("0", "false", "off", "no")


_FIELD_ALIAS = {
    "lang": "language",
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
    from .. import services

    return {
        "language": cfg.language,
        "theme": cfg.theme,
        "gui": cfg.gui,
        "dry_run": bool(cfg.dry_run),
        "console_on_start": cfg.console_on_start,
        "console_width": int(cfg.console_width or 0),
        "console_collapsed": bool(cfg.console_collapsed),
        "simple_view": bool(cfg.simple_view),
        "tools": [
            {
                "id": _tool_id(entry),
                "name": entry.get("name", ""),
                "source": entry.get("source", "user"),
                "enabled": cfg.tool_is_enabled(_tool_id(entry)),
                "path": entry.get("path", ""),
            }
            for entry in services.own_entries(cfg)
        ],
    }


def _tool_id(entry: dict) -> str:
    from .. import services

    return services.entry_id(entry)


def own_entries(cfg=None) -> list[dict]:
    from .. import services

    return services.own_entries(cfg)


def _tools_base() -> str:
    return settings_mod.tools_dir()


def _cache_dir() -> str:
    path = os.path.join(settings_mod.config_dir(), "cache")
    os.makedirs(path, exist_ok=True)
    return path


def _manifest(source: str) -> dict:
    try:
        with open(os.path.join(source, "tool.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _own_version(source: str) -> str:
    return str(_manifest(source).get("version") or "1.0.0")


def _own_name(source: str) -> str:
    return str(_manifest(source).get("name") or "").strip()


def _find_tool(cfg, target: str):
    """An installed tool row by id, folder name or name; hand-copied ones too.

    Looks at the folders in tools_dir as well as own_tools, so a tool
    copied in by hand is found without being registered first.
    """
    from .. import services

    tool = services.tool_of(target)
    if tool is None:
        return None
    wanted = services.tool_id_for(tool.folder)
    for entry in services.own_entries(cfg):
        if _tool_id(entry) == wanted:
            return entry
    return {"path": tool.folder, "id": wanted, "name": tool.name,
            "source": "user"}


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
    from .. import services

    present = {_tool_id(entry): entry for entry in services.own_entries(cfg)}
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
            "name": (_own_name(str(entry.get("path") or "")) if entry
                     else str(row.get("name") or "")) or tool_id,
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
            "name": _own_name(str(entry.get("path") or "")) or tool_id,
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
    """Read the catalogue online first, falling back to the local copy.

    The returned message names the source: ``online`` for a fresh download,
    ``cache`` for the copy kept on disk when the network fails, and ``disk``
    when nothing was fetched at all (no fallback exists after a failure).
    """
    path = os.path.join(_cache_dir(), "catalog.json")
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
    """A package kept on disk, so installing works without the network.

    A named version is matched exactly: ``<id>-<version>.tool`` or the plain
    ``<id>.tool`` whose manifest carries that version. An older package of the
    same tool is never handed back for a different version.
    """
    if not tool_id:
        return ""
    folder = _cache_dir()
    if version:
        exact = os.path.join(folder, f"{tool_id}-{version}.tool")
        if os.path.isfile(exact):
            return exact
    plain = os.path.join(folder, f"{tool_id}.tool")
    if os.path.isfile(plain):
        if not version:
            return plain
        if str(_manifest_file(plain).get("version") or "") == version:
            return plain
        return ""
    if version:
        return ""
    for name in sorted(os.listdir(folder)):
        if name.endswith(".tool") and name.rsplit("-", 1)[0] == tool_id:
            return os.path.join(folder, name)
    return ""


def _manifest_file(path: str) -> dict:
    """The tool.json of a cached package without unpacking it."""
    import zipfile
    try:
        with zipfile.ZipFile(path) as zf:
            names = [i.filename for i in zf.infolist() if not i.is_dir()]
            for name in names:
                if name == "tool.json" or name.endswith("/tool.json"):
                    data = json.loads(zf.read(name).decode("utf-8"))
                    return data if isinstance(data, dict) else {}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        return {}
    return {}


def _installed_version(tool_id: str, cfg=None) -> str:
    """The manifest version of the tool installed right now, or an empty string."""
    from .. import services

    return services.installed_version(tool_id, cfg)


def _size(path: str) -> str:
    try:
        return f"{os.path.getsize(path) / 1024:.0f} KiB"
    except OSError:
        return ""


def _one_line(text: str) -> str:
    return " ".join(str(text).split())
