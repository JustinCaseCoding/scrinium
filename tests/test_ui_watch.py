"""The tool file watcher: an edit under a tool folder flips a changed flag."""

from __future__ import annotations

import json
import os
import types

from scrinium import bridge, services


def _home(monkeypatch, tmp_path):
    home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    return home


def _tool_folder(home, name="demo"):
    folder = home / "scrinium" / "tools" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "tool.json").write_text(json.dumps(
        {"id": name, "name": name.title(), "version": "1.0.0"}), encoding="utf-8")
    (folder / "__init__.py").write_text(
        "def start():\n    return {'text': 'one'}\n", encoding="utf-8")
    return folder


def test_the_watcher_reports_a_changed_tool_folder_once(monkeypatch, tmp_path):
    home = _home(monkeypatch, tmp_path)
    folder = _tool_folder(home)
    monkeypatch.setattr(services, "tool_of", lambda wid: types.SimpleNamespace(
        id="demo", name="Demo", folder=str(folder)))
    assert bridge.watch_seed("demo")["ok"] is True
    assert bridge.watch_tool("demo")["changed"] is False
    init = folder / "__init__.py"
    init.write_text("def start():\n    return {'text': 'two'}\n",
                    encoding="utf-8")
    stamp = init.stat().st_mtime + 5
    os.utime(init, (stamp, stamp))
    assert bridge.watch_tool("demo")["changed"] is True
    assert bridge.watch_tool("demo")["changed"] is False


def test_the_watcher_ignores_bytecode_and_reports_unknown_tools(monkeypatch, tmp_path):
    home = _home(monkeypatch, tmp_path)
    folder = _tool_folder(home)
    (folder / "__pycache__").mkdir(exist_ok=True)
    cache = folder / "__pycache__" / "x.pyc"
    cache.write_bytes(b"pyc")
    monkeypatch.setattr(services, "tool_of", lambda wid: (
        types.SimpleNamespace(id="demo", folder=str(folder))
        if wid == "demo" else None))
    bridge.watch_seed("demo")
    future = cache.stat().st_mtime + 10
    os.utime(cache, (future, future))
    assert bridge.watch_tool("demo")["changed"] is False
    assert bridge.watch_tool("ghost")["ok"] is False
    assert bridge.watch_seed("ghost")["ok"] is False
