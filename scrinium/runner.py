"""Call installed tools from the console, without a window."""

from __future__ import annotations

import ast
import inspect
import json
import logging
import math
import os
import traceback

from . import core

LOG = logging.getLogger(__name__)

TRUE_WORDS = ("1", "true", "on", "yes", "y", "t")
FALSE_WORDS = ("0", "false", "off", "no", "n", "f")


def load(tool_id: str):
    """Find a tool by id, folder name or name for the console."""
    wanted = str(tool_id or "").strip().lower()
    if not wanted:
        return None
    tools = core.find_tools(load_disabled=True)
    for tool in tools:
        if tool.id.lower() == wanted:
            return tool
    for tool in tools:
        if core.tool_id(tool.folder).lower() == wanted:
            return tool
    for tool in tools:
        if tool.name.lower() == wanted:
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


def takes_kwargs(tool, action: str, fn=None) -> bool:
    target = fn if callable(fn) else (tool.module and _fn(tool.module, action))
    if target is None:
        return False
    names = kwarg_names(target)
    return names is None or bool(names)


def literal(text: str):
    """Keep what the shell handed over as a string, without guessing numbers."""
    return str(text)


def _literal_value(raw):
    """The value a word carries; only non-text literals are evaluated."""
    if not isinstance(raw, str):
        return raw
    if raw.strip()[:1] in ("[", "{"):
        try:
            return ast.literal_eval(raw)
        except (ValueError, SyntaxError, TypeError, MemoryError):
            return raw
    return raw


def _bool_word(raw):
    """The word as a bool, or None when it is not a true/false word."""
    if isinstance(raw, bool):
        return raw
    word = str(raw).strip().lower()
    if word in TRUE_WORDS:
        return True
    if word in FALSE_WORDS:
        return False
    return None


def _coerce(kind, raw):
    """Cast a word according to the declared setting type."""
    if kind is bool:
        value = _bool_word(raw)
        if value is None:
            raise ValueError(raw)
        return value
    if kind is int:
        if isinstance(raw, bool):
            raise ValueError(raw)
        if isinstance(raw, int):
            return raw
        if isinstance(raw, float):
            if not math.isfinite(raw) or not raw.is_integer():
                raise ValueError(raw)
            return int(raw)
        text = str(raw).strip()
        try:
            return int(text)
        except ValueError:
            number = float(text)
            if not math.isfinite(number) or not number.is_integer():
                raise ValueError(raw) from None
            return int(number)
    if kind is float:
        if isinstance(raw, bool):
            raise ValueError(raw)
        try:
            number = float(raw.strip() if isinstance(raw, str) else raw)
        except (TypeError, ValueError):
            raise ValueError(raw) from None
        if not math.isfinite(number):
            raise ValueError(raw)
        return number
    if kind is str:
        return "" if raw is None else str(raw)
    if raw is None:
        return None
    return kind(raw)


def _typed(kind, raw):
    try:
        return _coerce(kind, raw), None
    except (TypeError, ValueError):
        return raw, kind.__name__


def _schema_type(schema: dict, key: str):
    return schema[key][0] if key in schema else None


def parse_words(words: list[str], schema: dict | None = None
                ) -> tuple[dict, list[str], dict]:
    """Split words into key=value settings, plain words and bad values.

    With a schema the values are cast to the declared type; a word that
    does not fit is reported in the third dict instead of crashing.
    """
    pairs: dict = {}
    rest: list[str] = []
    bad: dict = {}
    for word in words:
        key, sep, raw = str(word).partition("=")
        name = key.strip()
        if sep and name:
            value = _literal_value(raw)
            kind = _schema_type(schema or {}, name)
            if kind is None:
                pairs[name] = value
                continue
            cast, error = _typed(kind, value)
            if error is None:
                pairs[name] = cast
            else:
                bad[name] = {"value": raw, "kind": error}
        else:
            rest.append(str(word))
    return pairs, rest, bad


def call(tool, action: str, args: list[str] | None = None,
         kwargs: dict | None = None, dry: bool = False,
         progress=None, cancel=None, fn_override=None) -> dict:
    if tool is None:
        return {"ok": False, "error": "no such tool"}
    module = _module(tool)
    if module is None:
        if not _enabled(tool):
            return {"ok": False, "error": "disabled"}
        return {"ok": False,
                "error": f"tool did not load: {getattr(tool, 'error', '') or 'no module'}"}

    fn = fn_override if callable(fn_override) else _fn(module, action)
    if fn is None:
        return {"ok": False, "error": f"tool has no {action}()"}

    args = list(args or [])
    kwargs = dict(kwargs or {})
    names = kwarg_names(fn)
    if names is not None:
        wrong = [k for k in kwargs if k not in names]
        if wrong:
            return {"ok": False,
                    "error": f"{action}() has no setting "
                             + ", ".join(sorted(wrong))}
    extra = {}
    if progress is not None and (names is None or "progress" in names):
        extra["progress"] = progress
    if cancel is not None and (names is None or "cancelled" in names):
        extra["cancelled"] = cancel
    need = _arity(fn)
    if need and not args and not kwargs and not extra:
        return {"ok": False, "error": f"{action}() needs an argument"}
    if dry and _takes_dry(fn):
        extra["dry"] = True

    os.environ["SCRINIUM_DRY"] = "1" if dry else "0"
    try:
        if kwargs or extra:
            raw = fn(*args[:need], **kwargs, **extra)
        elif need:
            raw = fn(*args[:need])
        else:
            raw = fn()
    except Exception as exc:
        LOG.exception("tool %s crashed",
                      getattr(tool, "id", None) or getattr(tool, "name", tool))
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}",
                "trace": traceback.format_exc()}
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
        if isinstance(raw.get("trace"), str) and raw["trace"]:
            result["trace"] = raw["trace"]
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
    schema = declared_settings(tool)
    values = {key: spec[1] for key, spec in schema.items()}
    try:
        with open(settings_path(tool_id), encoding="utf-8") as fh:
            saved = json.load(fh)
        if isinstance(saved, dict):
            for key, spec in schema.items():
                if key in saved:
                    cast, error = _typed(spec[0], saved[key])
                    if error is None:
                        values[key] = cast
    except (OSError, ValueError):
        pass
    return values


def _kw_values(tool, tool_id: str) -> dict:
    """The saved settings the tool declares, cast to their declared types."""
    schema = declared_settings(tool)
    return {k: v for k, v in read_settings(tool, tool_id).items()
            if k in schema}


def start_kwargs(tool, tool_id: str, values: dict | None = None) -> dict:
    """Settings for start(): saved ones only when start() takes keywords."""
    kwargs = _kw_values(tool, tool_id) if takes_kwargs(tool, "start") else {}
    kwargs.update(values or {})
    return kwargs


def call_kwargs(tool, tool_id: str, values: dict | None = None) -> dict:
    """Settings for any action: saved ones filtered by schema plus overrides."""
    kwargs = _kw_values(tool, tool_id)
    kwargs.update(values or {})
    return kwargs


def start_tool(tool, tool_id: str | None = None, dry: bool = False,
               values: dict | None = None, progress=None,
               cancel=None) -> dict:
    """The one runner path both the console and the window use to start a tool."""
    name = tool_id or getattr(tool, "id", "")
    kwargs = start_kwargs(tool, name, values)
    return call(tool, "start", [], kwargs, dry=dry, progress=progress,
                cancel=cancel)


def write_settings(tool, tool_id: str, values: dict) -> dict:
    schema = declared_settings(tool)
    clean = read_settings(tool, tool_id)
    for key, raw in values.items():
        if key not in schema:
            return {"ok": False, "error": f"unknown setting: {key}",
                    "known": sorted(schema)}
        kind = schema[key][0]
        try:
            clean[key] = _coerce(kind, raw)
        except (TypeError, ValueError):
            return {"ok": False,
                    "error": f"{key} expects {kind.__name__}: {raw}"}

    path = settings_path(tool_id)
    from . import util

    util.atomic_write_json(path, clean)
    return {"ok": True, "path": path, "values": clean}
