"""The shared command registry: one entry per command, built-ins and risk marks."""

from __future__ import annotations

import json
import types

from scrinium import bridge, console_history, settings as settings_mod, tool_commands


def module_with(**extra) -> types.ModuleType:
    mod = types.ModuleType("scrinium_tool_demo")
    mod.NAME = "Demo"
    mod.CHECKED = []

    def start():
        return {"text": "ran", "actions": [], "data": {}, "error": False}

    def preview():
        return {"files": [{"name": "a.pdf", "target": "Docs", "reason": ""}],
                "checked": 1, "moved": 1, "skipped": 0}

    def run_action(key):
        return {"text": f"action {key}"}

    def clean():
        return {"text": "cache dropped"}

    def delete_all():
        return {"text": "gone"}

    mod.start = start
    mod.preview = preview
    mod.run_action = run_action
    mod.COMMANDS = {"clean": (clean, "drop the cache", ["all"]),
                    "delete_all": (delete_all, "remove every rule")}
    for key, value in extra.items():
        setattr(mod, key, value)
    return mod


def tool(mod):
    return types.SimpleNamespace(id="demo", name="Demo", module=mod, error="")


def test_for_tool_lists_declared_and_builtin_commands():
    rows = tool_commands.for_tool(tool(module_with())
    )
    names = [row["name"] for row in rows]
    assert names[:2] == ["clean", "delete_all"]
    assert {"run", "preview", "undo"} <= set(names)
    clean = rows[0]
    assert clean["help"] == "drop the cache"
    assert clean["args"] == [{"value": "all", "label": "all"}]
    assert clean["dangerous"] is False
    delete = rows[1]
    assert delete["dangerous"] is True


def test_for_tool_drops_nothing_without_a_handler_and_keeps_dict_specs():
    mod = types.ModuleType("scrinium_tool_dict")
    mod.COMMANDS = {"boom": "not a callable",
                    "dict_cmd": {"fn": lambda: None, "help": ("en help", "de hilfe"),
                                 "label": "Dict", "dangerous": True}}
    mod.ui_event = lambda key, values: {"ok": True}
    rows = tool_commands.for_tool(tool(mod))
    names = [row["name"] for row in rows]
    assert "boom" in names
    assert "dict_cmd" in names
    dict_cmd = next(row for row in rows if row["name"] == "dict_cmd")
    assert dict_cmd["help"] == "en help"
    assert dict_cmd["label"] == "Dict"
    assert dict_cmd["dangerous"] is True
    assert tool_commands.for_tool(tool(mod), "de")[names.index("dict_cmd")]["help"] == "de hilfe"


def test_for_tool_without_module_is_empty():
    assert tool_commands.for_tool(types.SimpleNamespace(id="x", module=None)) == []


def test_clean_name_rejects_junk_and_keeps_underscores():
    assert tool_commands.clean_name("rule_add") == "rule_add"
    assert tool_commands.clean_name("a-b") == "a-b"
    assert tool_commands.clean_name("has space") == ""
    assert tool_commands.clean_name("") == ""
    assert tool_commands.clean_name("x" * 65) == ""


def test_dangerous_words_are_detected():
    assert tool_commands.is_dangerous("delete_all")
    assert tool_commands.is_dangerous("launch")
    assert tool_commands.is_dangerous("x", "overwrite files")
    assert not tool_commands.is_dangerous("preview")


def test_console_history_keeps_a_ring_buffer_per_tool():
    console_history.clear()
    try:
        for i in range(450):
            console_history.append("alpha", "info", f"line {i}")
        console_history.append("beta", "error", "beta broke")
        assert console_history.count("alpha") == console_history.BUFFER_PER_TOOL
        assert console_history.count("beta") == 1
        first = console_history.lines("alpha")[0]
        assert first["text"] == "line 50"
        merged = console_history.lines()
        assert len(merged) == console_history.BUFFER_PER_TOOL + 1
        assert merged[-1]["tool"] == "beta"
        only_errors = console_history.lines("", "error")
        assert [row["text"] for row in only_errors] == ["beta broke"]
        search = console_history.lines("", "info", "line 449")
        assert len(search) == 1
        since = console_history.lines("alpha", since=first["id"])
        assert len(since) == console_history.BUFFER_PER_TOOL - 1
        assert console_history.clear("alpha") == console_history.BUFFER_PER_TOOL
        assert console_history.count("alpha") == 0
        assert console_history.known() == [{"tool": "beta", "count": 1}]
    finally:
        console_history.clear()


def test_console_history_normalizes_levels_and_details():
    console_history.clear()
    try:
        row = console_history.append("alpha", "warning", "careful", "trace here")
        assert row["level"] == "warn"
        assert row["details"] == "trace here"
        assert row["time"].count(":") == 2
        assert console_history.append("alpha", "bogus", "x")["level"] == "info"
    finally:
        console_history.clear()


def _install(monkeypatch, tmp_path, mod):
    cfg_home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_home))
    tools = cfg_home / "scrinium" / "tools" / "demo"
    tools.mkdir(parents=True)
    (tools / "tool.json").write_text(
        json.dumps({"id": "demo", "name": "Demo", "version": "1.0.0"}),
        encoding="utf-8")
    (tools / "__init__.py").write_text(
        "def start():\n    return {'text': 'ran'}\n"
        "def preview():\n    return {'files': [], 'checked': 0, 'moved': 0, 'skipped': 0}\n",
        encoding="utf-8")
    monkeypatch.setattr(bridge, "_find_tool", lambda wid: tool(mod) if wid == "demo" else None)
    monkeypatch.setattr(bridge, "_is_enabled", lambda t: True)
    console_history.clear()
    return cfg_home


def test_bridge_tool_commands_and_palette(monkeypatch, tmp_path):
    mod = module_with()
    _install(monkeypatch, tmp_path, mod)
    monkeypatch.setattr(bridge.core, "find_tools", lambda: [tool(mod)])
    try:
        listed = bridge.tool_commands("demo")
        assert listed["ok"] is True
        assert "delete_all" in [row["name"] for row in listed["commands"]]
        palette = bridge.command_palette()
        assert palette["ok"] is True
        assert {row["tool"] for row in palette["commands"]} == {"demo"}
        assert any(row["dangerous"] and row["name"] == "delete_all"
                   for row in palette["commands"])
        assert bridge.tool_commands("ghost")["ok"] is False
    finally:
        console_history.clear()


def test_bridge_dry_run_persists_the_flag(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path, module_with())
    assert bridge.state()["settings"]["dry_run"] is False
    assert bridge.dry_run(True)["dry_run"] is True
    assert settings_mod.Settings.load().dry_run is True
    assert bridge.state()["settings"]["dry_run"] is True
    assert bridge.dry_run(False)["dry_run"] is False


def test_console_command_runs_a_named_command_and_logs_it(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path, module_with())
    try:
        out = bridge.console_command("demo", "clean", ["all"], {})
        assert out["ok"] is True
        assert out["text"] == "cache dropped"
        assert out["line"]["tool"] == "demo"
        assert out["line"]["level"] == "ok"
        rows = bridge.console_lines("demo")["lines"]
        assert [row["text"] for row in rows] == ["cache dropped"]
    finally:
        console_history.clear()


def test_console_command_reports_unknown_and_disabled(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path, module_with())
    monkeypatch.setattr(bridge, "_is_enabled", lambda t: False)
    try:
        out = bridge.console_command("demo", "clean", [], {})
        assert out["ok"] is False
        assert out["line"]["level"] == "error"
        assert bridge.console_command("demo", "bad name", [], {})["ok"] is False
        assert bridge.console_command("ghost", "clean", [], {})["ok"] is False
    finally:
        console_history.clear()


def test_console_command_dry_mode_turns_run_into_preview(monkeypatch, tmp_path):
    mod = module_with()
    ran = []
    mod.start = lambda: ran.append("start") or {"text": "ran"}
    _install(monkeypatch, tmp_path, mod)
    cfg = settings_mod.Settings.load()
    cfg.dry_run = True
    cfg.save()
    try:
        out = bridge.console_command("demo", "run", [], {})
        assert ran == []
        assert out["ok"] is True
        assert [f["name"] for f in out["preview"]["files"]] == ["a.pdf"]
        assert out["dry"] is True
        assert out["line"]["level"] == "warn"
        assert bridge.console_command("demo", "undo", [], {})["ok"] is False
    finally:
        console_history.clear()


def test_console_command_runs_ui_events_through_tool_ui(monkeypatch, tmp_path):
    mod = module_with()
    mod.ui_event = lambda key, values: {"ok": True, "text": f"ui {key}",
                                         "updates": {"status": {"text": "done"}}}
    mod.COMMANDS = {}
    _install(monkeypatch, tmp_path, mod)
    try:
        out = bridge.console_command("demo", "open_dialog", [], {"count": 2})
        assert out["ok"] is True
        assert out["text"] == "ui open_dialog"
        assert out["updates"]["status"]["text"] == "done"
        assert out["line"]["text"] == "ui open_dialog"
    finally:
        console_history.clear()


def test_console_macro_runs_steps_and_stops_on_failure(monkeypatch, tmp_path):
    mod = module_with()
    calls = []

    def first():
        calls.append("first")
        return {"text": "one"}

    def second():
        calls.append("second")
        return {"text": "two"}

    def boom():
        raise ValueError("no")

    mod.COMMANDS = {"first": (first, "step one"), "second": (second, "step two"),
                    "boom": (boom, "always fails")}
    _install(monkeypatch, tmp_path, mod)
    try:
        out = bridge.console_macro("demo", ["first", {"name": "second"},
                                            {"name": "boom"}, "first"])
        assert out["ok"] is False
        assert calls == ["first", "second"]
        assert [step["step"] for step in out["steps"]] == [1, 2, 3]
        assert out["steps"][2]["ok"] is False
        assert out["line"]["level"] == "error"
        lines = [row["text"] for row in bridge.console_lines("demo")["lines"]]
        assert any("one" == text for text in lines)
        assert any("two" == text for text in lines)
    finally:
        console_history.clear()


def test_console_macro_continues_when_step_allows_it(monkeypatch, tmp_path):
    mod = module_with()

    def boom():
        raise ValueError("no")

    def after():
        return {"text": "after"}

    mod.COMMANDS = {"boom": (boom, "always fails"), "after": (after, "runs anyway")}
    _install(monkeypatch, tmp_path, mod)
    try:
        out = bridge.console_macro("demo", [
            {"name": "boom", "only_on_success": False}, "after"])
        assert [step["step"] for step in out["steps"]] == [1, 2]
        assert out["steps"][1]["ok"] is True
        assert out["ok"] is False
    finally:
        console_history.clear()


def test_console_lines_and_clear_open_the_store(monkeypatch, tmp_path):
    _install(monkeypatch, tmp_path, module_with())
    console_history.append("demo", "warn", "watch out")
    try:
        read = bridge.console_lines("demo", "warn", "watch")
        assert [row["text"] for row in read["lines"]] == ["watch out"]
        assert read["tabs"] == [{"tool": "demo", "count": 1}]
        cleared = bridge.console_clear("demo")
        assert cleared["removed"] == 1
        assert cleared["tabs"] == []
    finally:
        console_history.clear()
