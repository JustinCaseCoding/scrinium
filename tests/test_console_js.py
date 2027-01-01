"""Run scrinium/console.js in node with a minimal DOM.

Covers the behaviour that only a live DOM shows: tabs and filters, the input
line with history, the inline confirmation for dangerous commands, the dry-run
switch, the collapse state with new-line counting and the Ctrl+K palette.
Skipped when node is not on PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "tests", "console_harness.js")

NODE = shutil.which("node") or shutil.which("nodejs")


def run_case(name: str):
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, HARNESS, name], capture_output=True,
                          text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_tabs_and_level_filter_show_the_matching_lines():
    out = run_case("tabs_and_filters")
    assert out["tabs"] == ["All", "alpha (1)", "beta (1)"]
    assert out["allCount"] == 2
    assert out["errorTexts"] == ["beta broke"]
    assert out["levelCalls"] == 1


def test_switching_a_tab_keeps_the_active_tab_and_filters_lines():
    out = run_case("tabs_survive_switch")
    assert out["tab"] == "beta"
    assert "beta line" in out["text"]
    assert "alpha line" not in out["text"]
    assert out["active"] == 1


def test_input_line_runs_a_command_and_keeps_history():
    out = run_case("command_from_input_logs_and_runs")
    assert out["commands"] == [["command", "alpha", "run", []]]
    assert out["history"] == ["run"]


def test_arrow_keys_walk_the_input_history():
    out = run_case("input_history_with_arrows")
    assert out["up1"] == "run"
    assert out["up2"] == "preview"
    assert out["down"] == "run"


def test_dangerous_command_asks_inline_and_needs_confirmation():
    out = run_case("dangerous_command_needs_bang")
    assert out["barShown"] is True
    assert out["beforeGo"] == 0
    assert out["afterNo"] == 0
    assert out["afterGo"] == 1


def test_bang_runs_a_dangerous_command_without_the_bar():
    out = run_case("bang_runs_dangerous_without_confirming")
    assert out["commands"] == [["command", "alpha", "delete_all", []]]


def test_dry_button_switches_the_global_flag():
    out = run_case("dry_toggle_persists")
    assert out["pressed"] == "true"
    assert out["calls"] == [["dry", True]]


def test_collapse_counts_new_lines_and_reopens():
    out = run_case("collapse_hides_and_counts_unread")
    assert out["collapsed"] is True
    assert out["panelClass"] is True
    assert out["unread"] == "1 new"
    assert out["badgeHidden"] is False
    assert out["open"] is False


def test_palette_searches_all_tools_and_runs_on_enter():
    out = run_case("palette_search_and_enter")
    assert out["open"] is True
    assert out["shown"] == ["delete_all"]
    assert out["barShown"] is True
    assert out["closed"] is True


def test_palette_escape_closes_it():
    assert run_case("palette_escape_closes") == {"closed": True}


def test_clear_empties_the_active_tab():
    out = run_case("clear_empties_the_tab")
    assert out["lines"] == 0
    assert out["calls"] == [["clear", ""]]


def test_help_lists_the_commands_of_the_active_tool():
    out = run_case("help_lists_commands")
    assert out["lines"] == ["run — Run the tool", "delete_all — Remove every rule"]


def test_ctrl_b_toggles_the_console():
    assert run_case("ctrl_b_toggles_collapse") == {"collapsed": True}


def test_macro_runs_every_step_through_the_bridge():
    out = run_case("macro_runs_all_steps_through_the_bridge")
    assert out["res"]["ok"] is True
    assert out["calls"] == [["macro", "alpha", [
        {"name": "preview", "label": "Preview first"}, "run"]]]


def test_macro_falls_back_to_running_each_step_without_the_bridge():
    out = run_case("macro_falls_back_to_steps_without_the_bridge")
    assert out["ok"] is True
    assert out["commands"] == [["command", "alpha", "preview", []],
                               ["command", "alpha", "run", []]]


def test_console_width_is_saved_in_the_page_and_the_bridge():
    out = run_case("console_width_persists")
    assert out["width"] == 420
    assert out["style"] == "420px"
    assert out["stored"] == 420
    assert out["saved"] == [["console_set", None, 420, False]]


def test_console_on_start_honours_on_off_and_last_state():
    out = run_case("console_start_mode_hides_on_off")
    assert out == {"collapsedOff": True, "collapsedOn": False,
                   "collapsedLast": True}


def test_the_resize_handle_changes_width_by_keyboard_and_saves():
    out = run_case("console_resize_handle_sets_width")
    assert out["width"] == 368
    assert out["saved"] == 1
