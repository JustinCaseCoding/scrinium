"""Call installed tools from the console, without a window."""

from __future__ import annotations

import ast
import inspect
import json
import os

from . import core


def load(tool_id: str):
    """Find a tool by id or name for the console, which asks before a run."""
    wanted = str(tool_id or "").strip().lower()
    for tool in core.find_tools(load_disabled=True):
        if tool.id.lower() == wanted or tool.name.lower() == wanted:
            return tool
    return None


def _fn(module, action: str):
    if not hasattr(module, action):
        return None
    fn = getattr(module, action)
    return fn if callable(fn) else None


def _arity(fn) -> int:
    try:
        params = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        return 0
    return len([p for p in params
                if p.default is p.empty
                and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)])


def kwarg_names(fn):
    """Names the function accepts by keyword, or None for **kwargs."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return set()
    if any(p.kind == p.VAR_KEYWORD for p in params.values()):
        return None
    return {name for name, p in params.items()
            if p.kind in (p.KEYWORD_ONLY, p.POSITIONAL_OR_KEYWORD)}


def _takes_dry(fn) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return "dry" in params or any(p.kind == p.VAR_KEYWORD
                                  for p in params.values())


def _module(tool):
    """The module of a tool, or None for a tool that is off or unloaded."""
    if tool is None:
        return None
    return getattr(tool, "module", None)


def _enabled(tool) -> bool:
    """True when nothing switched the tool off; plain modules count as on."""
    tool_id = getattr(tool, "id", None)
    if not isinstance(tool_id, str):
        return True
    return core.enabled(tool)


def supports(tool, action: str) -> bool:
    module = _module(tool)
    return module is not None and _fn(module, action) is not None


def takes_kwargs(tool, action: str) -> bool:
    if not supports(tool, action):
        return False
    names = kwarg_names(_fn(tool.module, action))
    return names is None or bool(names)


def literal(text: str):
    """Turn what the shell handed over into the closest python value."""
    try:
        return ast.literal_eval(str(text))
    except (ValueError, SyntaxError):
        return str(text)


def parse_words(words: list[str]) -> tuple[dict, list[str]]:
    """Split words into key=value settings and plain words."""
    pairs: dict = {}
    rest: list[str] = []
    for word in words:
        key, sep, raw = str(word).partition("=")
        if sep and key.strip():
            pairs[key.strip()] = literal(raw)
        else:
            rest.append(str(word))
    return pairs, rest


def call(tool, action: str, args: list[str] | None = None,
         kwargs: dict | None = None, dry: bool = False) -> dict:
    if tool is None:
        return {"ok": False, "error": "no such tool"}
    module = _module(tool)
    if module is None:
        if not _enabled(tool):
            return {"ok": False, "error": "disabled"}
        return {"ok": False,
                "error": f"tool did not load: {getattr(tool, 'error', '') or 'no module'}"}

    fn = _fn(module, action)
    if fn is None:
        return {"ok": False, "error": f"tool has no {action}()"}

    args = list(args or [])
    kwargs = dict(kwargs or {})
    need = _arity(fn)
    if need and not args and not kwargs:
        return {"ok": False, "error": f"{action}() needs an argument"}
    names = kwarg_names(fn)
    if names is not None:
        wrong = [k for k in kwargs if k not in names]
        if wrong:
            return {"ok": False,
                    "error": f"{action}() has no setting "
                             + ", ".join(sorted(wrong))}
    if dry and _takes_dry(fn):
        kwargs["dry"] = True

    os.environ["SCRINIUM_DRY"] = "1" if dry else "0"
    try:
        if kwargs:
            raw = fn(*args[:need], **kwargs)
        elif need:
            raw = fn(*args[:need])
        else:
            raw = fn()
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    finally:
        os.environ.pop("SCRINIUM_DRY", None)
    result = _result(raw)
    if dry:
        result["dry"] = True
    return result


def _result(raw) -> dict:
    if isinstance(raw, dict):
        ok = bool(raw.get("ok", not raw.get("error")))
        result = {"ok": ok, "result": raw}
        failed = raw.get("error")
        if not ok and isinstance(failed, str) and failed.strip():
            result["error"] = failed.strip()
        return result
    return {"ok": True, "result": raw}


def _text_of(raw) -> str:
    if not isinstance(raw, dict):
        return ""
    text = raw.get("text") or raw.get("message") or ""
    return text if isinstance(text, str) else ""


def describe(result: dict) -> str:
    if not result.get("ok"):
        for candidate in (_text_of(result.get("result")), result.get("error")):
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
        return "tool failed"
    raw = result.get("result")
    if isinstance(raw, dict):
        text = _text_of(raw)
        if text.strip():
            return text
        return json.dumps(raw, ensure_ascii=False, default=str)
    if isinstance(raw, (list, tuple)) and len(raw) == 2 \
            and isinstance(raw[0], bool):
        text = str(raw[1] or "").strip()
        return text or ("ok" if raw[0] else "failed")
    if isinstance(raw, str):
        return raw
    return json.dumps(raw, ensure_ascii=False, default=str)


def actions(result: dict) -> list[tuple[str, str]]:
    """The buttons a tool offers after a run: (label, key)."""
    raw = result.get("result")
    if not isinstance(raw, dict):
        return []
    rows = []
    for item in raw.get("actions") or []:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            rows.append((str(item[0]), str(item[1])))
    return rows


def commands(tool) -> dict:
    """The commands a tool declares for itself: name -> (fn, help)."""
    module = _module(tool)
    table = getattr(module, "COMMANDS", None) if module is not None else None
    if not isinstance(table, dict):
        return {}
    rows = {}
    for name, spec in table.items():
        if isinstance(spec, (list, tuple)) and spec:
            fn = spec[0]
            helper = str(spec[1]) if len(spec) > 1 else ""
        else:
            fn, helper = spec, ""
        if callable(fn):
            rows[str(name)] = (fn, helper)
    return rows


def declared_settings(tool) -> dict:
    """The tool's own settings: key -> (type, default, help)."""
    module = _module(tool)
    table = getattr(module, "SETTINGS", None) if module is not None else None
    if not isinstance(table, dict):
        return {}
    rows = {}
    for key, spec in table.items():
        if isinstance(spec, (list, tuple)) and len(spec) >= 2:
            kind, default = spec[0], spec[1]
            helper = str(spec[2]) if len(spec) > 2 else ""
        else:
            kind, default, helper = str, spec, ""
        rows[str(key)] = (kind, default, helper)
    return rows


def settings_path(tool_id: str) -> str:
    from . import settings as settings_mod

    return os.path.join(settings_mod.tools_dir(), f"{tool_id}.json")


def read_settings(tool, tool_id: str) -> dict:
    values = {key: spec[1] for key, spec in declared_settings(tool).items()}
    try:
        with open(settings_path(tool_id), encoding="utf-8") as fh:
            saved = json.load(fh)
        if isinstance(saved, dict):
            for key in values:
                if key in saved:
                    values[key] = saved[key]
    except (OSError, ValueError):
        pass
    return values


def write_settings(tool, tool_id: str, values: dict) -> dict:
    schema = declared_settings(tool)
    clean = read_settings(tool, tool_id)
    for key, raw in values.items():
        if key not in schema:
            return {"ok": False, "error": f"unknown setting: {key}",
                    "known": sorted(schema)}
        kind = schema[key][0]
        try:
            if kind is bool:
                word = str(raw).strip().lower()
                clean[key] = word in ("1", "true", "on", "yes")
            elif kind is int:
                clean[key] = int(raw)
            elif kind is float:
                clean[key] = float(raw)
            else:
                clean[key] = str(raw)
        except (TypeError, ValueError):
            return {"ok": False,
                    "error": f"{key} expects {kind.__name__}: {raw}"}

    path = settings_path(tool_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = json.dumps(clean, indent=2, ensure_ascii=False) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return {"ok": True, "path": path, "values": clean}
