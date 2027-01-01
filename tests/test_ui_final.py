"""The #37 backend pieces: console settings, simple view, .toolcfg, watcher and rule list."""

from __future__ import annotations

import json
import types

from scrinium import bridge, services, settings as settings_mod, toolcfg, tool_ui


def _tool_module():
    mod = types.ModuleType("scrinium_tool_rules")
    mod.NAME = "Rules"
    mod.COMMANDS = {}
    return mod


def _home(monkeypatch, tmp_path):
    home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    return home


# -- rule list component ----------------------------------------------------

def test_rulelist_component_normalizes_extensions_and_folders():
    tree = tool_ui.normalize({
        "type": "rulelist", "id": "rules", "title": "Sorting rules",
        "action": "rule_edit",
        "items": [
            {"ext": ".pdf", "folder": "Documents"},
            {"extension": ".jpg", "target": "Photos"},
            [".zip", "Archives"],
        ],
    })
    node = tree["children"][0]
    assert node["type"] == "rulelist"
    assert node["title"] == "Sorting rules"
    assert node["action"] == "rule_edit"
    assert node["items"] == [
        {"ext": ".pdf", "folder": "Documents"},
        {"ext": ".jpg", "folder": "Photos"},
        {"ext": ".zip", "folder": "Archives"},
    ]


def test_rulelist_accepts_a_mapping_and_aliases():
    tree = tool_ui.normalize({"type": "rules",
                              "items": {".pdf": "Docs", ".txt": "Notes"}})
    node = tree["children"][0]
    assert node["type"] == "rulelist"
    assert node["items"] == [{"ext": ".pdf", "folder": "Docs"},
                             {"ext": ".txt", "folder": "Notes"}]
    again = tool_ui.normalize({"type": "rule_list",
                               "data": {"items": [{"ext": "x", "folder": "y"}]}})
    assert again["children"][0]["type"] == "rulelist"
    assert again["children"][0]["items"] == [{"ext": "x", "folder": "y"}]


def test_rulelist_rows_can_be_patched_by_id():
    tree = tool_ui.normalize({"type": "rulelist", "id": "rules",
                              "items": [{"ext": ".pdf", "folder": "Docs"}]})
    assert tree["children"][0]["items"][0]["ext"] == ".pdf"
    patched = tool_ui._updates({"rules": {"items": [{"ext": ".zip",
                                                     "folder": "Archives"}]}})
    assert patched["rules"]["items"] == [{"ext": ".zip", "folder": "Archives"}]


def test_chart_click_target_is_kept():
    tree = tool_ui.normalize({"type": "chart", "kind": "bar",
                              "data": [1, 2, 3], "click": "pick_series"})
    node = tree["children"][0]
    assert node["click"] == "pick_series"


# -- console settings and simple view ---------------------------------------

def test_console_settings_are_saved_and_loaded(monkeypatch, tmp_path):
    _home(monkeypatch, tmp_path)
    cfg = settings_mod.Settings.load()
    assert (cfg.console_on_start, cfg.console_width) == ("last", 0)
    out = bridge.console_set(on_start="off", width=420, collapsed=True)
    assert out["ok"] is True
    assert out["console_on_start"] == "off"
    assert out["console_width"] == 420
    assert out["console_collapsed"] is True
    again = settings_mod.Settings.load()
    assert (again.console_on_start, again.console_width,
            again.console_collapsed) == ("off", 420, True)
    assert bridge.state()["settings"]["console_width"] == 420


def test_console_on_start_accepts_only_known_modes(monkeypatch, tmp_path):
    _home(monkeypatch, tmp_path)
    out = bridge.console_set(on_start="sometimes")
    assert out["console_on_start"] == "last"
    out = bridge.console_set(width=-5)
    assert out["console_width"] == 0
    out = bridge.console_set(width=99999)
    assert out["console_width"] == 1200


def test_simple_view_switches_and_persists(monkeypatch, tmp_path):
    _home(monkeypatch, tmp_path)
    assert bridge.state()["settings"]["simple_view"] is False
    assert bridge.simple_view(True)["simple_view"] is True
    assert settings_mod.Settings.load().simple_view is True
    assert bridge.state()["settings"]["simple_view"] is True
    assert bridge.simple_view(False)["simple_view"] is False
    assert bridge.simple_view()["simple_view"] is False
