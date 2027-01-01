"""Macros a tool declares: a button or console line runs several commands in order."""

from __future__ import annotations

import json
import types

from scrinium import bridge, services, tool_commands


def _module(calls):
    mod = types.ModuleType("scrinium_tool_macros")

    def preview():
        calls.append("preview")
        return {"files": [{"name": "a.pdf", "target": "Docs", "reason": ""}],
                "checked": 1, "moved": 1, "skipped": 0}

    def run():
        calls.append("run")
        return {"text": "sorted", "ok": True}

    def clean():
        calls.append("clean")
        return {"text": "cleaned"}

    mod.NAME = "Macros"
    mod.start = run
    mod.preview = preview
    mod.COMMANDS = {"clean": (clean, "drop the cache")}
    mod.MACROS = {
        "publish": [{"name": "preview"}, {"name": "run", "only_on_success": True}],
        "tidy": ["clean", ("clean", ["all"])],
    }
    return mod


def _tool(mod):
    return types.SimpleNamespace(id="demo", name="Demo", module=mod, error="")


def _real_tool(folder, mod, monkeypatch):
    """A core.Tool the services layer can also find by id."""
    from scrinium import core

    tool = core.Tool(folder=str(folder), name="Demo", ident="demo", module=mod)
    monkeypatch.setattr(services, "tool_of",
                        lambda wid: tool if wid == "demo" else None)
    return tool


def test_macros_are_listed_as_commands_with_steps():
    rows = tool_commands.for_tool(_tool(_module([])))
    names = [row["name"] for row in rows]
    assert "publish" in names and "tidy" in names
    publish = next(row for row in rows if row["name"] == "publish")
    assert publish["macro"] == [
        {"name": "preview", "args": [], "only_on_success": True},
        {"name": "run", "args": [], "only_on_success": True},
    ]
    tidy = next(row for row in rows if row["name"] == "tidy")
    assert tidy["macro"][1] == {"name": "clean", "args": ["all"],
                                "only_on_success": True}


def test_a_macro_without_steps_is_not_a_command():
    mod = _module([])
    mod.MACROS = {"empty": [], "junk": "nope"}
    names = [row["name"] for row in tool_commands.for_tool(_tool(mod))]
    assert "empty" not in names and "junk" not in names


def test_console_command_runs_a_declared_macro_in_order(monkeypatch, tmp_path):
    home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    folder = home / "scrinium" / "tools" / "demo"
    folder.mkdir(parents=True)
    (folder / "tool.json").write_text(json.dumps(
        {"id": "demo", "name": "Demo", "version": "1.0.0"}), encoding="utf-8")
    (folder / "__init__.py").write_text("def start():\n    return {'text': 'ok'}\n",
                                        encoding="utf-8")
    calls = []
    mod = _module(calls)
    core_tool = _real_tool(folder, mod, monkeypatch)
    monkeypatch.setattr(bridge, "_find_tool", lambda wid: core_tool if wid == "demo" else None)
    monkeypatch.setattr(bridge, "_is_enabled", lambda t: True)
    try:
        out = bridge.console_command("demo", "publish", [], {})
        assert out["ok"] is True
        assert calls == ["preview", "run"]
        assert [step["step"] for step in out["steps"]] == [1, 2]
        lines = [row["text"] for row in bridge.console_lines("demo")["lines"]]
        assert any("Step 1: preview" in text for text in lines)
        assert any("Step 2: run" in text for text in lines)
    finally:
        from scrinium import console_history

        console_history.clear()


def test_tool_ui_event_routes_a_macro_name(monkeypatch, tmp_path):
    home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    calls = []
    mod = _module(calls)
    folder = home / "scrinium" / "tools" / "demo"
    folder.mkdir(parents=True, exist_ok=True)
    core_tool = _real_tool(folder, mod, monkeypatch)
    monkeypatch.setattr(bridge, "_find_tool", lambda wid: core_tool if wid == "demo" else None)
    monkeypatch.setattr(bridge, "_is_enabled", lambda t: True)
    try:
        out = bridge.tool_ui_event("demo", "publish", {})
        assert out["ok"] is True
        assert calls == ["preview", "run"]
        assert len(out["steps"]) == 2
    finally:
        from scrinium import console_history

        console_history.clear()


def test_a_macro_step_cannot_recurse_into_itself(monkeypatch, tmp_path):
    home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    calls = []
    mod = _module(calls)
    mod.MACROS = {"loop": ["loop"]}
    monkeypatch.setattr(bridge, "_find_tool", lambda wid: _tool(mod) if wid == "demo" else None)
    monkeypatch.setattr(bridge, "_is_enabled", lambda t: True)
    try:
        out = bridge.console_command("demo", "loop", [], {})
        assert out["ok"] is False
        assert calls == []
    finally:
        from scrinium import console_history

        console_history.clear()
