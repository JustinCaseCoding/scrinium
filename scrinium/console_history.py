"""The console history: lines per tool plus one shared list, capped per tool.

The console survives tool switches and window reloads, so the lines live here
in the bridge, not in the page. Each tool keeps its own ring buffer; ``all``
is the merged view the "All" tab shows. Every line has a time, level, tool and
text, and optionally copyable details.
"""

from __future__ import annotations

import threading
import time

BUFFER_PER_TOOL = 400
LEVELS = ("info", "warn", "error", "ok")
LEVEL_ALIASES = {"warning": "warn", "done": "ok", "success": "ok",
                 "failure": "error", "fail": "error"}

_LOCK = threading.Lock()
_LINES: dict[str, list[dict]] = {}
_NEXT_ID = 0


def _clean_level(level) -> str:
    word = str(level or "info").strip().lower()
    word = LEVEL_ALIASES.get(word, word)
    return word if word in LEVELS else "info"


def _stamp(now: float | None = None) -> str:
    return time.strftime("%H:%M:%S", time.localtime(now if now is not None else time.time()))


def _clean_text(text) -> str:
    if text is None:
        return ""
    line = str(text)
    if len(line) > 8000:
        line = line[:8000]
    return line


def append(tool: str, level: str, text: str, details: str = "",
           now: float | None = None) -> dict:
    """One new line for a tool's console; returns the line that was stored."""
    global _NEXT_ID
    key = str(tool or "scrinium")[:80]
    line_text = _clean_text(text)
    with _LOCK:
        _NEXT_ID += 1
        entry = {"id": _NEXT_ID, "time": _stamp(now),
                 "level": _clean_level(level), "tool": key, "text": line_text}
        if details:
            entry["details"] = _clean_text(details)[:16000]
        box = _LINES.setdefault(key, [])
        box.append(entry)
        if len(box) > BUFFER_PER_TOOL:
            del box[:len(box) - BUFFER_PER_TOOL]
        return dict(entry)


def lines(tool: str | None = None, level: str = "", search: str = "",
          since: int = 0) -> list[dict]:
    """The visible lines: one tool, or every tool when ``tool`` is empty.

    ``since`` is the last id the caller already has; only newer lines come back.
    """
    wanted = str(level or "").strip().lower()
    if wanted in LEVEL_ALIASES:
        wanted = LEVEL_ALIASES[wanted]
    if wanted not in LEVELS:
        wanted = ""
    needle = str(search or "").strip().lower()
    key = str(tool or "").strip()
    with _LOCK:
        if key:
            rows = list(_LINES.get(key, []))
        else:
            rows = []
            for name in sorted(_LINES):
                rows.extend(_LINES[name])
            rows.sort(key=lambda item: item["id"])
        out = []
        for item in rows:
            if since and item["id"] <= int(since):
                continue
            if wanted and item["level"] != wanted:
                continue
            if needle and needle not in (item["text"] + " " + item["tool"]).lower():
                continue
            out.append(dict(item))
        return out


def count(tool: str | None = None, level: str = "", search: str = "",
          since: int = 0) -> int:
    return len(lines(tool, level, search, since))


def clear(tool: str | None = None) -> int:
    """Drop the lines of one tool, or all of them; returns how many went."""
    key = str(tool or "").strip()
    with _LOCK:
        if key:
            removed = len(_LINES.pop(key, []))
            return removed
        removed = sum(len(rows) for rows in _LINES.values())
        _LINES.clear()
        return removed


def last_id() -> int:
    with _LOCK:
        return _NEXT_ID


def known() -> list[dict]:
    """Per-tool counts, so the UI can build the tabs after a reload."""
    with _LOCK:
        return [{"tool": name, "count": len(rows)}
                for name, rows in sorted(_LINES.items())]
