"""Call installed tools from the console, without a window."""

from __future__ import annotations

import inspect
import json

LEGACY = {"start": "starte"}


def load(tool_id: str):
    from . import core

    wanted = str(tool_id or "").strip().lower()
    for tool in core.find_tools():
        if tool.id.lower() == wanted or tool.name.lower() == wanted:
            return tool
    return None


def _fn(module, action: str):
    name = action if hasattr(module, action) else LEGACY.get(action, "")
    if not name or not hasattr(module, name):
        return None
    fn = getattr(module, name)
    return fn if callable(fn) else None


def _arity(fn) -> int:
    try:
        params = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        return 0
    return len([p for p in params
                if p.default is p.empty
                and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)])


def call(tool, action: str, args: list[str]) -> dict:
    fn = _fn(tool.module, action)
    if fn is None:
        return {"ok": False, "error": f"tool has no {action}()"}

    args = list(args or [])
    need = _arity(fn)
    if need and not args:
        return {"ok": False, "error": f"{action}() needs an argument"}

    try:
        raw = fn(*args[:need]) if need else fn()
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    return _result(raw)


def _result(raw) -> dict:
    if isinstance(raw, dict):
        ok = bool(raw.get("ok", not raw.get("error")))
        return {"ok": ok, "result": raw}
    return {"ok": True, "result": raw}


def describe(result: dict) -> str:
    if not result.get("ok"):
        return str(result.get("error") or "tool failed")
    raw = result.get("result")
    if isinstance(raw, dict):
        text = raw.get("text") or raw.get("message")
        if isinstance(text, str) and text.strip():
            return text
    if isinstance(raw, (list, tuple)) and len(raw) == 2 \
            and isinstance(raw[0], bool):
        text = str(raw[1] or "").strip()
        return text or ("ok" if raw[0] else "failed")
    if isinstance(raw, str):
        return raw
    return json.dumps(raw, ensure_ascii=False, default=str)
