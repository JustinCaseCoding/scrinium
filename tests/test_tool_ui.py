import logging
from types import SimpleNamespace

import pytest

from scrinium import bridge, tool_ui


def fake_tool(**attrs):
    module = SimpleNamespace(**attrs)
    return SimpleNamespace(module=module)


def test_normalize_list_becomes_column_and_keeps_text():
    tree = tool_ui.normalize([
        {"type": "heading", "text": "<b>Title</b>", "level": 2},
        {"type": "text", "text": "plain", "size": "sm"},
    ])
    assert tree["type"] == "col"
    assert tree["children"][0]["text"] == "<b>Title</b>"
    assert tree["children"][0]["level"] == 2
    assert tree["children"][1]["size"] == "sm"


def test_normalize_grid_placement_is_clamped():
    tree = tool_ui.normalize({
        "type": "grid",
        "children": [
            {"type": "text", "text": "a", "at": [10, 2, 8, 3]},
            {"type": "text", "text": "b", "at": [0, 0, 99, 0]},
        ],
    })
    assert tree["children"][0]["at"] == [10, 2, 3, 3]
    assert tree["children"][1]["at"] == [1, 1, 12, 1]


def test_normalize_rejects_unknown_component_and_bad_id():
    with pytest.raises(tool_ui.UiError):
        tool_ui.normalize({"type": "iframe", "src": "x"})
    with pytest.raises(tool_ui.UiError):
        tool_ui.normalize({"type": "button", "label": "x", "id": "bad id"})


def test_normalize_button_defaults_and_controls():
    tree = tool_ui.normalize({
        "type": "button",
        "label": "Run",
        "action": "run",
        "variant": "unknown",
        "size": "huge",
        "color": "#ab12cd",
        "width": 120,
        "height": 48,
    })
    node = tree["children"][0]
    assert node["variant"] == "secondary"
    assert node["size"] == "md"
    assert node["color"] == "#ab12cd"
    assert node["width"] == 120
    assert node["height"] == 48


def test_normalize_input_select_slider_and_table():
    tree = tool_ui.normalize([
        {"type": "input", "id": "name", "label": "Name", "value": "x", "min": 0, "max": 9, "step": 1},
        {"type": "path", "id": "folder", "label": "Folder", "value": "~/Downloads"},
        {"type": "select", "id": "mode", "label": "Mode", "options": ["a", {"value": "b", "label": "B"}], "value": "b"},
        {"type": "slider", "id": "level", "label": "Level", "min": 0, "max": 10, "step": 0, "value": 50},
        {"type": "table", "columns": ["A", "B"], "rows": [["1", 2], ["3"]]},
    ])
    nodes = {item["id"]: item for item in tree["children"] if "id" in item}
    assert nodes["name"]["multiline"] is False
    assert nodes["folder"]["value"] == "~/Downloads"
    assert nodes["mode"]["options"] == [
        {"value": "a", "label": "a"},
        {"value": "b", "label": "B"},
    ]
    assert nodes["level"]["step"] == 1
    assert nodes["level"]["value"] == 10
    assert tree["children"][-1]["rows"] == [["1", "2"], ["3"]]


def test_normalize_chart_kinds():
    tree = tool_ui.normalize([
        {"type": "chart", "kind": "line", "data": [1, 2, 3], "height": 999},
        {"type": "chart", "kind": "gauge", "data": {"value": 120, "min": 0, "max": 100}},
        {"type": "chart", "kind": "pie", "data": {"labels": ["a", "b"], "values": [2, 3]}},
    ])
    line, gauge, pie = tree["children"]
    assert line["data"]["values"] == [1, 2, 3]
    assert line["height"] == 600
    assert gauge["data"] == {"value": 100, "min": 0, "max": 100, "label": ""}
    assert pie["data"]["labels"] == ["a", "b"]
    with pytest.raises(tool_ui.UiError):
        tool_ui.normalize({"type": "chart", "kind": "donut", "data": []})


def test_normalize_limits_depth_and_count():
    deep = {"type": "text", "text": "x"}
    for _ in range(13):
        deep = {"type": "col", "children": [deep]}
    with pytest.raises(tool_ui.UiError):
        tool_ui.normalize(deep)
    many = [{"type": "text", "text": "x"} for _ in range(301)]
    with pytest.raises(tool_ui.UiError):
        tool_ui.normalize(many)


def test_read_without_ui_returns_fallback():
    result = tool_ui.read(fake_tool())
    assert result == {"ok": True, "ui": None}


def test_read_catches_ui_error_and_returns_trace():
    def broken():
        raise RuntimeError("boom")

    result = tool_ui.read(fake_tool(ui=broken))
    assert result["ok"] is False
    assert "boom" in result["error"]
    assert "RuntimeError" in result["trace"]


def test_read_logs_a_crashing_ui(caplog):
    def broken():
        raise RuntimeError("ui boom")

    tool = fake_tool(ui=broken)
    tool.id = "logui"
    with caplog.at_level(logging.ERROR, logger="scrinium.tool_ui"):
        tool_ui.read(tool)
    assert any(r.exc_info for r in caplog.records)
    assert "logui" in caplog.text and "ui boom" in caplog.text


def test_event_logs_a_crashing_handler(caplog):
    def ui_event(key, values):
        raise RuntimeError("event boom")

    tool = fake_tool(ui_event=ui_event)
    tool.id = "logevent"
    with caplog.at_level(logging.ERROR, logger="scrinium.tool_ui"):
        result = tool_ui.event(tool, "run", {})
    assert result["ok"] is False
    assert "Traceback" in result["trace"]
    assert any(r.exc_info for r in caplog.records)
    assert "logevent" in caplog.text and "event boom" in caplog.text


def test_event_returns_text_and_updates():
    def ui_event(key, values):
        return {"text": f"{key}:{values.get('folder')}",
                "updates": {"status": {"text": "done", "disabled": True}}}

    result = tool_ui.event(fake_tool(ui_event=ui_event), "run", {"folder": "~/x"})
    assert result["ok"] is True
    assert result["text"] == "run:~/x"
    assert result["updates"] == {"status": {"text": "done", "disabled": True}}


def test_event_can_return_new_ui_tree():
    def ui_event(key, values):
        return {"ui": {"type": "text", "text": "new"}}

    result = tool_ui.event(fake_tool(ui_event=ui_event), "reload", {})
    assert result["ui"] == {"type": "col", "children": [{"type": "text", "text": "new", "size": "md"}]}


def test_event_marks_error_result():
    def ui_event(key, values):
        return {"error": "failed"}

    result = tool_ui.event(fake_tool(ui_event=ui_event), "run", {})
    assert result["ok"] is False
    assert result["error"] == "failed"


def test_bridge_unknown_tool_returns_error(monkeypatch):
    monkeypatch.setattr(bridge.core, "find_tools", lambda: [])
    result = bridge.tool_ui("missing")
    assert result["ok"] is False
    assert result["ui"] is None
    assert "missing" in result["error"]
    event = bridge.tool_ui_event("missing", "run", {})
    assert event["ok"] is False
    assert event["error"] == result["error"]


def test_bridge_reads_tool_ui_and_routes_events(monkeypatch):
    seen = []

    def ui_event(key, values):
        seen.append((key, values))
        return {"text": "ok"}

    tool = fake_tool(ui=lambda: [{"type": "text", "text": "hello"}], ui_event=ui_event)
    tool.id = "demo"
    monkeypatch.setattr(bridge.core, "find_tools", lambda: [tool])
    result = bridge.tool_ui("demo")
    assert result["ok"] is True
    assert result["ui"]["children"][0]["text"] == "hello"
    event = bridge.tool_ui_event("demo", "run", {"x": 1, "drop": object()})
    assert event["text"] == "ok"
    assert seen == [("run", {"x": 1})]


def test_event_falls_back_to_run_action_and_catches_exceptions():
    calls = []

    def run_action(key):
        calls.append(key)
        return {"text": "legacy"}

    result = tool_ui.event(fake_tool(run_action=run_action), "run", {"x": 1})
    assert result["text"] == "legacy"
    assert calls == ["run"]

    def broken(key):
        raise ValueError("bad action")

    result = tool_ui.event(fake_tool(run_action=broken), "run", {})
    assert result["ok"] is False
    assert "bad action" in result["error"]
    assert "ValueError" in result["trace"]


def test_event_marks_reload_without_rerendering():
    def ui_event(key, values):
        return {"reload": True, "text": "reloaded"}

    result = tool_ui.event(fake_tool(ui_event=ui_event), "reload", {})
    assert result["ok"] is True
    assert result["reload"] is True
    assert result["ui"] is None
    assert result["text"] == "reloaded"


def test_event_without_reload_has_no_reload_key():
    result = tool_ui.event(fake_tool(ui_event=lambda key, values: {"text": "ok"}), "run", {})
    assert "reload" not in result


def test_bridge_reload_rereads_ui_tree(monkeypatch):
    reads = []

    def ui():
        reads.append(1)
        return [{"type": "text", "text": f"read {len(reads)}"}]

    def ui_event(key, values):
        return {"reload": True, "text": "changed"}

    tool = fake_tool(ui=ui, ui_event=ui_event)
    tool.id = "demo"
    monkeypatch.setattr(bridge.core, "find_tools", lambda: [tool])
    result = bridge.tool_ui_event("demo", "reload", {})
    assert result["ok"] is True
    assert result["text"] == "changed"
    assert "reload" not in result
    assert len(reads) == 1
    assert result["ui"]["children"][0]["text"] == "read 1"


def test_bridge_reload_reports_a_broken_ui(monkeypatch):
    def ui():
        raise RuntimeError("ui broke")

    tool = fake_tool(ui=ui, ui_event=lambda key, values: {"reload": True})
    tool.id = "demo"
    monkeypatch.setattr(bridge.core, "find_tools", lambda: [tool])
    result = bridge.tool_ui_event("demo", "reload", {})
    assert result["ok"] is False
    assert result["ui"] is None
    assert "ui broke" in result["error"]
    assert "RuntimeError" in result["trace"]


def test_bridge_reload_prefers_the_fresh_tree(monkeypatch):
    def ui():
        return [{"type": "text", "text": "fresh"}]

    def ui_event(key, values):
        return {"ui": [{"type": "text", "text": "stale"}], "reload": True}

    tool = fake_tool(ui=ui, ui_event=ui_event)
    tool.id = "demo"
    monkeypatch.setattr(bridge.core, "find_tools", lambda: [tool])
    result = bridge.tool_ui_event("demo", "reload", {})
    assert result["ui"]["children"][0]["text"] == "fresh"
    assert "reload" not in result


def test_updates_accept_table_rows_and_columns():
    updates = tool_ui._updates({
        "tbl": {"rows": [["1", 2], ["3"]], "columns": ["A", "B"], "bogus": 1},
        "bad id": {"text": "x"},
        "empty": {"bogus": 1},
    })
    assert updates == {"tbl": {"rows": [["1", "2"], ["3"]], "columns": ["A", "B"]}}


def test_update_patch_keys_cover_documented_fields():
    for key in ("text", "label", "title", "value", "disabled", "loading",
                "hidden", "options", "data", "tone", "color", "rows", "columns"):
        assert key in tool_ui.UPDATE_KEYS