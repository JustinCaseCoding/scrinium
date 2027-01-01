"""Run scrinium/tool_ui.js in node with a minimal DOM.

Skipped when node is not on PATH: the renderer checks below are the only
place where the event pipeline can be exercised without a browser.
"""

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "tests", "tool_ui_harness.js")

NODE = shutil.which("node") or shutil.which("nodejs")


def run_case(name: str):
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, HARNESS, name], capture_output=True,
                          text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_event_patches_only_listed_components():
    out = run_case("event_patches_updates_only")
    assert out["calls"] == [["run", {"name": "changed"}]]
    assert out["statusText"] == "done"
    assert out["sameNode"] == 1
    assert out["childCount"] == 1
    assert out["loading"] is False
    assert out["logs"] == [["info", "sorted 12"]]


def test_event_ignores_unknown_ids():
    out = run_case("event_ignores_missing_ids")
    assert out == {"status": "idle", "other": "keep", "ghosts": 0}


def test_event_errors_reach_the_log():
    out = run_case("event_error_goes_to_log")
    assert out["logs"] == [["error", "bad input"], ["error", "Traceback: x"]]
    assert out["loading"] is False


def test_event_reload_calls_the_reload_hook():
    out = run_case("event_reload_calls_reload")
    assert out == {"reloads": ["reload"], "trees": 0}


def test_update_value_sets_control_and_slider_output():
    out = run_case("update_value_sets_control_and_slider_output")
    assert out == {"input": "b", "slider": "7", "output": "7"}


def test_update_table_rows_replaces_the_table():
    out = run_case("update_table_rows")
    assert out == {"cells": ["3", "4", "5", "6"]}


def test_update_swaps_the_tree_in_place():
    out = run_case("update_swaps_the_tree_in_place")
    assert out == {"roots": 1, "text": "two", "buttonGone": 0}


def test_update_without_a_root_returns_null():
    assert run_case("update_without_a_root_returns_null") == {"result": True}


def test_stale_live_event_is_dropped():
    assert run_case("stale_live_event_is_dropped") == {"text": "new", "calls": 2}


def test_rulelist_renders_rows_and_patches_items():
    out = run_case("rulelist_renders_rows_and_patches_items")
    assert out["before"] == 2
    assert out["firstExt"] == ".pdf"
    assert out["after"] == 1
    assert out["cells"] == [".zip", "Archives"]
    assert out["calls"] == [["rule_edit", "", "", None]]


def test_rulelist_remove_sends_the_row():
    out = run_case("rulelist_remove_sends_the_row")
    assert out["calls"] == [["rule_edit", ".pdf", "Docs", "0"]]
    assert out["rows"] == 1


def test_chart_click_sends_label_and_value():
    out = run_case("chart_click_sends_label_and_value")
    assert out["calls"] == [["pick_series", "Feb", "8", "1", "sales"]]
    assert out["barLabel"] == "Feb"
    assert out["barTip"] == "Feb: 8"


def test_chart_threshold_marks_over_bars():
    out = run_case("chart_threshold_marks_over_bars")
    assert out["over"] == [False, True]
    assert out["tips"] == ["a: 2", "b: 9"]


def test_chart_hover_shows_a_tooltip():
    out = run_case("chart_hover_shows_a_tooltip")
    assert out["text"] == "Jan: 4"
    assert out["visible"] is True
    assert out["hiddenAfter"] is True
