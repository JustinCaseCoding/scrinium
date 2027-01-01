"""Export and import settings and rules as a ``.toolcfg`` JSON file.

A ``.toolcfg`` carries what the user configured, never code and never
paths outside the config folder: the preferences of ``config.json`` plus the
saved values of the installed tools (``tools/<id>.json``) and their declared
rules. Importing merges what the file names; every key it does not name stays
as it is, so importing an old file never wipes a newer setting.
"""

from __future__ import annotations

import json
import os
from dataclasses import fields

from . import util
from .settings import (CONSOLE_ON_START, GUI_MODES, THEMES, TOOLCFG_KIND,
                       TOOLCFG_SUFFIX, Settings, config_dir, tools_dir)

__all__ = ["TOOLCFG_SUFFIX"]

MAX_BYTES = 512 * 1024

EXPORTED = ("language", "theme", "accent", "gui", "dry_run",
            "console_on_start", "console_width", "console_collapsed",
            "simple_view", "tools_enabled")

BOOL_KEYS = ("dry_run", "console_collapsed", "simple_view")
INT_KEYS = ("console_width",)


def default_path(name: str = "scrinium") -> str:
    """Where the picker suggests saving: the home folder, not the config."""
    safe = "".join(ch for ch in str(name or "scrinium")
                   if ch.isalnum() or ch in "-_") or "scrinium"
    return os.path.join(os.path.expanduser("~"), safe + ".toolcfg")


def _tool_settings() -> dict:
    """The saved values of every tool: ``tools/<id>.json`` beside the config."""
    rows = {}
    base = tools_dir()
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return rows
    for name in names:
        if not name.endswith(".json"):
            continue
        ident = name[:-5]
        path = os.path.join(base, name)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            rows[ident] = {str(k): v for k, v in data.items()
                           if isinstance(k, str) and k}
    return rows


def _rules() -> dict:
    """Per-tool rules a tool saved under its own ``rules`` key, if any."""
    rows = {}
    for ident, values in _tool_settings().items():
        if isinstance(values.get("rules"), dict):
            rows[ident] = values["rules"]
    return rows


def export_data() -> dict:
    cfg = Settings.load()
    data = {name: getattr(cfg, name) for name in EXPORTED}
    return {"kind": TOOLCFG_KIND, "version": 1, "settings": data,
            "tools": _tool_settings(), "rules": _rules()}


def export_to(path: str) -> dict:
    """Write the current settings and rules to ``path`` as JSON."""
    target = os.path.abspath(os.path.expanduser(str(path or "")))
    if not target:
        return {"ok": False, "message": "missing_path", "path": ""}
    if not target.lower().endswith(".toolcfg"):
        target += ".toolcfg"
    data = export_data()
    try:
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
        util.atomic_write_json(target, data)
    except OSError as exc:
        return {"ok": False, "message": "write_failed", "error": str(exc),
                "path": target}
    return {"ok": True, "path": target, "settings": len(data["settings"]),
            "tools": len(data["tools"])}


def _read(path: str) -> tuple[bool, str, dict]:
    target = os.path.abspath(os.path.expanduser(str(path or "")))
    if not path:
        return False, "missing_path", {}
    if not os.path.isfile(target):
        return False, "not_found", {}
    try:
        size = os.path.getsize(target)
    except OSError:
        return False, "not_found", {}
    if size > MAX_BYTES:
        return False, "too_large", {}
    try:
        with open(target, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return False, "unreadable", {}
    if not isinstance(data, dict):
        return False, "unreadable", {}
    if data.get("kind") and data.get("kind") != TOOLCFG_KIND:
        return False, "wrong_kind", {}
    return True, "ok", data


def _clean_settings(raw) -> dict:
    out = {}
    if not isinstance(raw, dict):
        return out
    for name in EXPORTED:
        if name not in raw:
            continue
        value = raw[name]
        if name in BOOL_KEYS:
            if isinstance(value, bool):
                out[name] = value
        elif name in INT_KEYS:
            try:
                out[name] = max(0, min(1200, int(value)))
            except (TypeError, ValueError):
                continue
        elif name == "language":
            if value in ("en", "de"):
                out[name] = value
        elif name == "theme":
            if value in THEMES:
                out[name] = value
        elif name == "gui":
            if value in GUI_MODES:
                out[name] = value
        elif name == "console_on_start":
            if value in CONSOLE_ON_START:
                out[name] = value
        elif name == "accent":
            if isinstance(value, str) and value:
                out[name] = value.lower()[:16]
        elif name == "tools_enabled":
            if isinstance(value, dict):
                out[name] = {str(k)[:80]: bool(v)
                             for k, v in list(value.items())[:200]
                             if isinstance(k, str)}
    return out


def import_from(path: str) -> dict:
    """Merge the settings and rules of a ``.toolcfg`` file into this config."""
    ok, message, data = _read(path)
    if not ok:
        return {"ok": False, "message": message, "applied": []}
    cfg = Settings.load()
    applied = []
    for name, value in _clean_settings(data.get("settings")).items():
        setattr(cfg, name, value)
        applied.append(name)
    if applied:
        cfg.save()
    tools = 0
    if isinstance(data.get("tools"), dict):
        base = tools_dir()
        for ident, values in list(data["tools"].items())[:200]:
            if not isinstance(ident, str) or not ident:
                continue
            if not isinstance(values, dict):
                continue
            safe = "".join(ch for ch in ident if ch.isalnum() or ch in "-_")
            if not safe or safe != ident:
                continue
            target = os.path.join(base, safe + ".json")
            merged = {}
            try:
                with open(target, encoding="utf-8") as fh:
                    old = json.load(fh)
                if isinstance(old, dict):
                    merged = old
            except (OSError, ValueError):
                pass
            merged.update({str(k): v for k, v in list(values.items())[:100]
                           if isinstance(k, str)})
            try:
                util.atomic_write_json(target, merged)
                tools += 1
            except OSError:
                continue
    return {"ok": True, "message": "ok", "applied": applied, "tools": tools,
            "path": os.path.abspath(os.path.expanduser(str(path or "")))}


def field_names() -> tuple:
    return tuple(item.name for item in fields(Settings))
