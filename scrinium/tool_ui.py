"""Validate and normalize tool UI trees and UI events."""

from __future__ import annotations

import inspect
import logging
import math
import re
import traceback

from . import texts

LOG = logging.getLogger(__name__)

MAX_DEPTH = 12
MAX_NODES = 300
MAX_TEXT = 4000
MAX_ROWS = 200
MAX_COLS = 24

TEXT_TYPES = ("heading", "text", "label", "code", "badge", "divider", "markdown")
INPUT_TYPES = ("input", "path", "switch", "checkbox", "select", "slider")
CONTENT_TYPES = ("button", "table", "chart", "rulelist")
CONTAINER_TYPES = ("grid", "row", "col", "section")
ALL_TYPES = set(TEXT_TYPES + INPUT_TYPES + CONTENT_TYPES + CONTAINER_TYPES)
TYPE_ALIASES = {"rules": "rulelist", "rule_list": "rulelist",
                "rule-list": "rulelist", "rule": "rulelist",
                "md": "markdown"}
CHART_KINDS = ("line", "bar", "sparkline", "pie", "gauge")
VARIANTS = ("primary", "secondary", "danger", "ghost")
TONES = ("neutral", "info", "success", "warn", "error")
SIZES = ("sm", "md", "lg")
UPDATE_KEYS = ("text", "label", "title", "value", "disabled", "loading",
               "hidden", "options", "data", "tone", "color", "rows", "columns",
               "items", "threshold")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
COLOR_RE = re.compile(r"^(#[0-9A-Fa-f]{3,8}|[A-Za-z][A-Za-z0-9_-]{0,31})$")


class UiError(ValueError):
    """A tool UI tree does not follow the contract."""


def _text(value, limit: int = MAX_TEXT) -> str:
    if value is None:
        return ""
    return str(value)[:limit]


def _bool(value) -> bool:
    return value if isinstance(value, bool) else bool(value)


def _number(value, default: float = 0) -> float:
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return int(number) if number.is_integer() else number


def _size(value, default: str = "md") -> str:
    word = str(value or default).lower()
    return word if word in SIZES else default


def _text_size(value, default: str = "md") -> str:
    word = str(value or default).lower()
    return word if word in SIZES + ("xl",) else default


def _color(value) -> str:
    if value is None or value == "":
        return ""
    word = str(value).strip()
    if COLOR_RE.match(word):
        return word
    raise UiError("bad color value")


def _placement(value):
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise UiError("at must be [column, row, width, height]")
    try:
        col, row, width, height = (int(item) for item in value)
    except (TypeError, ValueError):
        raise UiError("at must contain four numbers")
    col = max(1, min(12, col))
    width = max(1, min(13 - col, width))
    row = max(1, row)
    height = max(1, height)
    return [col, row, width, height]


def _ident(value) -> str:
    if value is None or value == "":
        return ""
    word = str(value)
    if not ID_RE.match(word):
        raise UiError(f"bad id: {word}")
    return word


def _children(raw, depth: int, state: dict) -> list[dict]:
    items = raw.get("children")
    if items is None:
        return []
    if not isinstance(items, (list, tuple)):
        raise UiError("children must be a list")
    return [_node(item, depth + 1, state) for item in items]


def _options(raw) -> list[dict]:
    if not isinstance(raw, (list, tuple)):
        return []
    rows = []
    for item in raw[:MAX_ROWS]:
        if isinstance(item, dict):
            value = _text(item.get("value", ""), 200)
            label = _text(item.get("label", value), 200)
        else:
            value = _text(item, 200)
            label = value
        rows.append({"value": value, "label": label})
    return rows


def _plain(value, depth: int = 0):
    if depth > 4:
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, str):
            return value[:MAX_TEXT]
        return value
    if isinstance(value, (list, tuple)):
        return [_plain(item, depth + 1) for item in list(value)[:MAX_ROWS]]
    if isinstance(value, dict):
        out = {}
        for key, item in list(value.items())[:MAX_COLS]:
            if isinstance(key, str) and len(key) <= 80:
                clean = _plain(item, depth + 1)
                if clean is not None:
                    out[key] = clean
        return out
    return None


def _chart_data(raw, kind: str) -> dict:
    data = raw.get("data")
    if isinstance(data, (list, tuple)):
        data = {"values": list(data)}
    if not isinstance(data, dict):
        data = {}

    if kind == "gauge":
        low = _number(data.get("min", 0))
        high = _number(data.get("max", 100))
        if high <= low:
            high = low + 1
        value = max(low, min(high, _number(data.get("value", low))))
        return {"value": value, "min": low, "max": high,
                "label": _text(data.get("label", ""), 200)}

    labels = [_text(item, 80) for item in list(data.get("labels") or [])[:MAX_ROWS]]
    values = [_number(item) for item in list(data.get("values") or [])[:MAX_ROWS]]
    out = {"labels": labels, "values": values}
    if "threshold" in data:
        out["threshold"] = _number(data.get("threshold"))
    if data.get("unit") is not None:
        out["unit"] = _text(data.get("unit"), 32)
    return out


def _rules_items(raw) -> list[dict]:
    """The rows of a rule list: an extension and the folder it maps to."""
    items = raw.get("items")
    if items is None and isinstance(raw.get("data"), dict):
        items = raw["data"].get("items")
    if isinstance(items, dict):
        items = [{"ext": key, "folder": value} for key, value in items.items()]
    if not isinstance(items, (list, tuple)):
        return []
    rows = []
    for item in list(items)[:MAX_ROWS]:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            ext, folder = item[0], item[1]
        elif isinstance(item, dict):
            ext = item.get("ext") or item.get("extension") or ""
            folder = item.get("folder") or item.get("target") or ""
        else:
            continue
        ident = _ident(item.get("id")) if isinstance(item, dict) else ""
        row = {"ext": _text(ext, 32), "folder": _text(folder, 400)}
        if ident:
            row["id"] = ident
        rows.append(row)
    return rows


def _node(raw, depth: int, state: dict) -> dict:
    if not isinstance(raw, dict):
        raise UiError("every component must be a dict")
    if depth > MAX_DEPTH:
        raise UiError("ui tree is too deep")
    state["count"] = state.get("count", 0) + 1
    if state["count"] > MAX_NODES:
        raise UiError("ui tree has too many components")

    kind = str(raw.get("type") or "").lower().strip()
    kind = TYPE_ALIASES.get(kind, kind)
    if not kind:
        if raw.get("children") is not None:
            kind = "col"
        else:
            raise UiError("component needs a type")
    if kind not in ALL_TYPES:
        raise UiError(f"unknown component: {kind}")

    node = {"type": kind}
    ident = _ident(raw.get("id"))
    if ident:
        node["id"] = ident
    placement = _placement(raw.get("at"))
    if placement:
        node["at"] = placement
    if _bool(raw.get("hidden", False)):
        node["hidden"] = True

    if kind in CONTAINER_TYPES:
        if kind == "section":
            title = _text(raw.get("title", ""), 200)
            if title:
                node["title"] = title
        node["children"] = _children(raw, depth, state)
        return node

    if kind == "heading":
        node["text"] = _text(raw.get("text", ""))
        node["level"] = max(1, min(3, int(_number(raw.get("level", 2), 2))))
        node["size"] = _size(raw.get("size"))
        color = _color(raw.get("color"))
        if color:
            node["color"] = color
    elif kind == "markdown":
        node["text"] = _text(raw.get("text", ""))
    elif kind == "rulelist":
        node["title"] = _text(raw.get("title", ""), 200)
        node["items"] = _rules_items(raw)
        action = _text(raw.get("action", ""), 80)
        if action:
            node["action"] = action
    elif kind == "text":
        node["text"] = _text(raw.get("text", ""))
        node["size"] = _size(raw.get("size"))
        color = _color(raw.get("color"))
        if color:
            node["color"] = color
    elif kind == "label":
        node["text"] = _text(raw.get("text", ""))
        if raw.get("for") is not None:
            node["for"] = _ident(raw.get("for"))
    elif kind == "code":
        node["text"] = _text(raw.get("text", ""))
        if raw.get("language") is not None:
            node["language"] = _text(raw.get("language"), 40)
    elif kind == "badge":
        node["text"] = _text(raw.get("text", ""))
        tone = str(raw.get("tone") or "neutral").lower()
        node["tone"] = tone if tone in TONES else "neutral"
        color = _color(raw.get("color"))
        if color:
            node["color"] = color
    elif kind == "divider":
        pass
    elif kind in ("input", "path"):
        node["label"] = _text(raw.get("label", ""), 200)
        node["value"] = _text(raw.get("value", ""))
        node["placeholder"] = _text(raw.get("placeholder", ""), 200)
        node["disabled"] = _bool(raw.get("disabled", False))
        action = _text(raw.get("action", ""), 80)
        if action:
            node["action"] = action
        if kind == "input":
            node["multiline"] = _bool(raw.get("multiline", False))
            for name in ("min", "max", "step"):
                if raw.get(name) is not None:
                    node[name] = _number(raw.get(name))
    elif kind in ("switch", "checkbox"):
        node["label"] = _text(raw.get("label", ""), 200)
        node["value"] = _bool(raw.get("value", False))
        node["disabled"] = _bool(raw.get("disabled", False))
        action = _text(raw.get("action", ""), 80)
        if action:
            node["action"] = action
    elif kind == "select":
        node["label"] = _text(raw.get("label", ""), 200)
        node["value"] = _text(raw.get("value", ""), 200)
        node["options"] = _options(raw.get("options"))
        node["disabled"] = _bool(raw.get("disabled", False))
        action = _text(raw.get("action", ""), 80)
        if action:
            node["action"] = action
    elif kind == "slider":
        node["label"] = _text(raw.get("label", ""), 200)
        low = _number(raw.get("min", 0))
        high = _number(raw.get("max", 100))
        if high <= low:
            high = low + 1
        step = _number(raw.get("step", 1), 1)
        if step <= 0:
            step = 1
        value = max(low, min(high, _number(raw.get("value", low))))
        node.update({"value": value, "min": low, "max": high, "step": step,
                     "disabled": _bool(raw.get("disabled", False)),
                     "live": _bool(raw.get("live", False))})
        action = _text(raw.get("action", ""), 80)
        if action:
            node["action"] = action
    elif kind == "button":
        node["label"] = _text(raw.get("label", ""), 200)
        action = _text(raw.get("action", ""), 80)
        if action:
            node["action"] = action
        variant = str(raw.get("variant") or "secondary").lower()
        node["variant"] = variant if variant in VARIANTS else "secondary"
        node["size"] = _size(raw.get("size"))
        node["disabled"] = _bool(raw.get("disabled", False))
        node["loading"] = _bool(raw.get("loading", False))
        if raw.get("icon") is not None:
            icon = _text(raw.get("icon"), 40)
            if re.match(r"^[a-z0-9_]+$", icon):
                node["icon"] = icon
        color = _color(raw.get("color"))
        if color:
            node["color"] = color
        width = raw.get("width")
        if width == "full":
            node["width"] = "full"
        elif width is not None:
            node["width"] = max(32, min(800, int(_number(width, 160))))
        height = raw.get("height")
        if height is not None:
            node["height"] = max(24, min(200, int(_number(height, 40))))
    elif kind == "table":
        columns = [_text(item, 120) for item in list(raw.get("columns") or [])[:MAX_COLS]]
        rows = []
        raw_rows = raw.get("rows")
        if isinstance(raw_rows, (list, tuple)):
            for row in list(raw_rows)[:MAX_ROWS]:
                if not isinstance(row, (list, tuple)):
                    continue
                rows.append([_text(cell, 500) for cell in list(row)[:MAX_COLS]])
        node["columns"] = columns
        node["rows"] = rows
    elif kind == "chart":
        chart_kind = str(raw.get("kind") or "bar").lower()
        if chart_kind not in CHART_KINDS:
            raise UiError(f"unknown chart kind: {chart_kind}")
        node["kind"] = chart_kind
        node["data"] = _chart_data(raw, chart_kind)
        title = _text(raw.get("title", ""), 200)
        if title:
            node["title"] = title
        height = raw.get("height")
        if height is not None:
            node["height"] = max(80, min(600, int(_number(height, 220))))
        click = _text(raw.get("click", ""), 80)
        if click:
            node["click"] = click
    return node


def normalize(raw) -> dict | None:
    """Turn a tool's ui() result into the normalized component tree."""
    if raw is None:
        return None
    state = {"count": 0}
    if isinstance(raw, (list, tuple)):
        return {"type": "col",
                "children": [_node(item, 1, state) for item in raw]}
    if not isinstance(raw, dict):
        raise UiError("ui() must return a dict or a list")
    if not raw.get("type"):
        if raw.get("children") is None:
            raise UiError("root needs a type or children")
        return _node({"type": "col", "children": raw.get("children")}, 0, state)
    node = _node(raw, 0, state)
    if node["type"] not in CONTAINER_TYPES:
        return {"type": "col", "children": [node]}
    return node


def read(tool) -> dict:
    """Read and normalize the ui() of a loaded tool, without raising."""
    module = getattr(tool, "module", None)
    if module is None:
        message = getattr(tool, "error", "") or "no module"
        return {"ok": False, "ui": None,
                "error": texts.say("ui.error", msg=message), "trace": ""}
    fn = getattr(module, "ui", None)
    if not callable(fn):
        return {"ok": True, "ui": None}
    try:
        return {"ok": True, "ui": normalize(fn())}
    except UiError as exc:
        return {"ok": False, "ui": None,
                "error": texts.say("ui.invalid", msg=exc),
                "trace": traceback.format_exc()}
    except Exception as exc:
        LOG.exception("tool %s crashed in ui()", getattr(tool, "id", tool))
        return {"ok": False, "ui": None,
                "error": texts.say("ui.error", msg=exc),
                "trace": traceback.format_exc()}


def _values(raw) -> dict:
    if not isinstance(raw, dict):
        return {}
    out = {}
    for key, value in list(raw.items())[:MAX_COLS]:
        if isinstance(key, str) and len(key) <= 80:
            clean = _plain(value)
            if clean is not None:
                out[key] = clean
    return out


def _rows(raw) -> list[list[str]]:
    rows = []
    if not isinstance(raw, (list, tuple)):
        return rows
    for row in list(raw)[:MAX_ROWS]:
        if not isinstance(row, (list, tuple)):
            continue
        rows.append([_text(cell, 500) for cell in list(row)[:MAX_COLS]])
    return rows


def _updates(raw) -> dict:
    if not isinstance(raw, dict):
        return {}
    out = {}
    for ident, patch in list(raw.items())[:MAX_NODES]:
        if not isinstance(ident, str) or not ID_RE.match(ident):
            continue
        if not isinstance(patch, dict):
            continue
        clean = {}
        for key in UPDATE_KEYS:
            if key not in patch:
                continue
            value = patch[key]
            if key in ("text", "label", "title"):
                clean[key] = _text(value)
            elif key in ("disabled", "loading", "hidden"):
                clean[key] = _bool(value)
            elif key == "options":
                clean[key] = _options(value)
            elif key == "value":
                if isinstance(value, (str, int, float, bool)) or value is None:
                    clean[key] = _plain(value)
            elif key in ("tone", "color"):
                clean[key] = _text(value, 80)
            elif key == "data":
                clean[key] = _plain(value)
            elif key == "rows":
                clean[key] = _rows(value)
            elif key == "columns":
                clean[key] = [_text(item, 120)
                              for item in (list(value)[:MAX_COLS]
                                           if isinstance(value, (list, tuple))
                                           else [])]
            elif key == "items":
                clean[key] = _rules_items({"items": value})
            elif key == "threshold":
                clean[key] = _number(value)
        if clean:
            out[ident] = clean
    return out


def _invoke(fn, key: str, values: dict):
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return fn(key, values)
    positional = [p for p in params
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    varargs = any(p.kind == p.VAR_POSITIONAL for p in params)
    if varargs or len(positional) >= 2:
        return fn(key, values)
    if len(positional) == 1:
        return fn(key)
    return fn()


def event(tool, key: str, values: dict | None = None) -> dict:
    """Call a tool UI event and normalize its result."""
    module = getattr(tool, "module", None)
    key = str(key or "").strip()
    if module is None:
        return {"ok": False, "text": "", "ui": None, "updates": {},
                "error": texts.say("ui.action_failed",
                                   msg=getattr(tool, "error", "") or "no module"),
                "trace": ""}
    if not key:
        return {"ok": False, "text": "", "ui": None, "updates": {},
                "error": texts.say("ui.action_failed", msg="missing action"),
                "trace": ""}
    fn = getattr(module, "ui_event", None)
    if not callable(fn):
        fn = getattr(module, "run_action", None)
    if not callable(fn):
        return {"ok": False, "text": "", "ui": None, "updates": {},
                "error": texts.say("ui.action_failed",
                                   msg=f"no ui_event() or run_action() for {key}"),
                "trace": ""}
    try:
        raw = _invoke(fn, key, _values(values))
    except Exception as exc:
        LOG.exception("tool %s crashed in ui_event(%s)",
                      getattr(tool, "id", tool), key)
        return {"ok": False, "text": "", "ui": None, "updates": {},
                "error": texts.say("ui.action_failed", msg=exc),
                "trace": traceback.format_exc()}

    if raw is None:
        return {"ok": True, "text": "", "ui": None, "updates": {}}
    if not isinstance(raw, dict):
        return {"ok": True, "text": _text(raw), "ui": None, "updates": {}}

    error = bool(raw.get("error", False))
    ok = bool(raw.get("ok", not error))
    text = _text(raw.get("text") or raw.get("message") or "")
    try:
        ui = normalize(raw.get("ui")) if raw.get("ui") is not None else None
    except UiError as exc:
        LOG.exception("tool %s returned an invalid ui tree in %s",
                      getattr(tool, "id", tool), key)
        return {"ok": False, "text": text, "ui": None, "updates": {},
                "error": texts.say("ui.invalid", msg=exc),
                "trace": traceback.format_exc()}
    out = {"ok": ok, "text": text, "ui": ui,
           "updates": _updates(raw.get("updates"))}
    if raw.get("reload"):
        out["reload"] = True
    if not ok:
        out["error"] = text or _text(raw.get("error")) or texts.say("ui.action_failed", msg=key)
        if raw.get("trace"):
            out["trace"] = _text(raw.get("trace"))
    elif raw.get("trace"):
        out["trace"] = _text(raw.get("trace"))
    return out
