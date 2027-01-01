"""Run scrinium/window.js in node with a minimal DOM.

Checks what only a live DOM shows: the start button is blocked while a run is
in flight, a late preview answer never lands on another tool, and preview
errors and counts reach the panel instead of "No items found". Skipped when
node is not on PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "tests", "window_harness.js")

NODE = shutil.which("node") or shutil.which("nodejs")

SCRIPTS = ("window.js", "modern_ui/window.js")
MODERN = ("modern_ui/window.js",)


def run_case(name: str, script: str = "window.js"):
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, HARNESS, name, script], capture_output=True,
                          text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


@pytest.mark.parametrize("script", SCRIPTS)
def test_double_click_starts_the_tool_once(script):
    out = run_case("double_click_starts_once", script)
    assert out["starts"] == 1, f"{script}: the start button fired twice"
    assert out["during"]["disabled"] is True
    assert out["during"]["ariaBusy"] == "true"
    assert out["after"]["disabled"] is False
    assert out["after"]["ariaBusy"] is None


@pytest.mark.parametrize("script", SCRIPTS)
def test_busy_state_survives_a_rerender(script):
    out = run_case("busy_persists_through_render", script)
    assert out["during"]["disabled"] is True
    assert out["during"]["ariaBusy"] == "true"
    assert out["during"]["title"] == "Running …"
    assert out["sidebarDisabled"] is True
    assert out["after"]["disabled"] is False


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_sidebar_has_no_play_shortcut(script):
    """Issue #65: a tool card only selects; the right pane starts the run."""
    out = run_case("sidebar_card_only_selects", script)
    assert out["starts"] == []
    assert out["selected"] == "Beta"
    assert out["cardButtons"] == 4


@pytest.mark.parametrize("script", SCRIPTS)
def test_busy_flag_blocks_a_second_tool(script):
    out = run_case("busy_flag_blocks_same_tool_twice", script)
    assert out["starts"] == ["start:alpha"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_fast_switch_drops_the_late_preview(script):
    out = run_case("fast_switch_drops_late_preview", script)
    assert "beta.txt" in out["area"]
    assert "alpha.txt" not in out["area"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_switching_tools_clears_the_old_preview(script):
    out = run_case("switch_shows_no_stale_preview", script)
    assert "alpha.txt" in out["before"]
    assert "alpha.txt" not in out["during"]
    assert "beta.txt" in out["after"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_preview_error_is_shown_instead_of_an_empty_panel(script):
    out = run_case("preview_error_is_shown", script)
    assert out["text"] == "Preview failed: cannot read the source folder"
    assert out["role"] == "alert"


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_rejected_preview_call_is_not_an_empty_panel(script):
    out = run_case("a_rejected_preview_is_not_empty", script)
    assert out["text"] == "Preview failed: bridge gone"


@pytest.mark.parametrize("script", SCRIPTS)
def test_preview_counts_and_the_row_limit_are_shown(script):
    out = run_case("preview_counts_and_row_limit", script)
    assert out["title"] == "Preview"
    assert out["rowCount"] == 50
    assert out["counts"] == ["Checked: 250", "Moved: 240", "Skipped: 10"]
    assert out["more"] == "Showing 50 of 250"
    assert "No items found" not in out["text"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_an_empty_preview_without_an_error_shows_no_warning(script):
    out = run_case("preview_is_silent_without_error", script)
    assert out["text"] == ""


@pytest.mark.parametrize("script", SCRIPTS)
def test_preview_error_text_is_translated(script):
    out = run_case("preview_error_in_german", script)
    assert out["text"] == "Vorschau fehlgeschlagen: kaputt"
    assert out["counts"] == ["Geprüft: 3", "Verschoben: 2", "Übersprungen: 1"]
    assert out["title"] == "Vorschau"


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_configured_theme_wins_over_the_system(script):
    """A light theme from config.json must hold although the system is dark."""
    out = run_case("theme_from_state", script)
    assert out["dark"] is False


@pytest.mark.parametrize("script", SCRIPTS)
def test_a_dark_theme_from_state_paints_dark(script):
    assert run_case("theme_dark_from_state", script)["dark"] is True


@pytest.mark.parametrize("script", SCRIPTS)
def test_system_theme_follows_the_operating_system(script):
    assert run_case("theme_system_follows_the_os", script)["dark"] is True


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_tool_header_shows_the_manifest_description(script):
    out = run_case("header_shows_the_manifest_description", script)
    assert out["first"]["desc"] == "Sorts example files."
    assert out["first"]["author"] == "A"
    assert out["second"] == "Broken check"


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_checksum_is_the_full_computed_value_inside_the_details(script):
    out = run_case("header_shows_the_manifest_description", script)
    assert out["first"]["checksum"] == "a" * 64
    assert out["first"]["detailsHidden"] is False
    assert out["betaDetailsHidden"] is True


@pytest.mark.parametrize("script", SCRIPTS)
def test_installed_catalogue_rows_keep_an_enabled_update_action(script):
    out = run_case("catalogue_installed_rows_keep_an_update_action", script)
    assert [row["text"] for row in out["before"]] == ["Update", "Update", "Install"]
    assert all(row["disabled"] is False for row in out["before"]), out
    assert out["calls"] == ["update:alpha"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_progress_steps_show_and_cancel_reaches_the_tool(script):
    out = run_case("progress_shows_and_cancel_reaches_the_tool", script)
    assert out["before"]["title"] == "Running …"
    assert out["before"]["cancelShown"] is True
    assert out["before"]["cancelDisabled"] is False
    assert out["during"]["title"] == "2 of 5"
    assert out["afterCancel"]["calls"] == ["cancel"]
    assert out["afterCancel"]["cancelText"] == "Cancelling …"
    assert out["afterCancel"]["cancelDisabled"] is True
    assert out["after"]["title"] == "Start"
    assert out["after"]["cancelHidden"] is True
@pytest.mark.parametrize("script", MODERN)
def test_the_sidebar_rows_are_material_list_items(script):
    out = run_case("sidebar_list_items", script)
    assert out["rows"] == 3
    assert out["role"] == "listitem"
    assert "m3-list-item" in out["cardClass"]
    assert "m3-list-leading" in out["leading"]
    assert '<svg class="ico ' in out["leadingGlyph"] and 'aria-hidden="true"' in out["leadingGlyph"]
    assert out["headline"] == "Alpha"
    assert out["selected"] == "true"
    assert "m3-list-trailing" in out["pillClass"]
    assert "is-on" in out["pillClass"]
    assert out["pillRole"] == "menu"
    assert out["offSupporting"].endswith("Off")
    assert "not ready" in out["missingSupporting"]
    assert "m3-list-missing" in out["missingClass"]
    assert out["runPlacement"] == ""
    assert "is-filled" in out["leadingGlyph"], "the selected row uses the filled icon variant"


def test_list_items_and_ripple_are_material_three_rules():
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = open(os.path.join(ROOT, "scrinium", "modern_ui", "window.js"), encoding="utf-8").read()
    assert "m3-list-item" in code and "m3-list-leading" in code and "m3-list-trailing" in code
    assert "m3-list-supporting" in code
    assert "function bindRipple" in code and "m3-ripple" in code
    html = open(os.path.join(ROOT, "scrinium", "modern_ui", "window.html"), encoding="utf-8").read()
    assert ".m3-list-item" in html
    assert "background: var(--md-secondary-container)" in html.split(".m3-list-item.is-selected")[1].split("}")[0]


@pytest.mark.parametrize("script", MODERN)
def test_a_pointer_press_adds_the_material_ripple(script):
    out = run_case("ripple_on_pointer_press", script)
    assert out["count"] == 1


@pytest.mark.parametrize("script", MODERN)
def test_reduced_motion_skips_the_ripple(script):
    assert run_case("ripple_off_with_reduced_motion", script)["count"] == 0


@pytest.mark.parametrize("script", MODERN)
def test_a_run_shows_progress_and_a_snackbar(script):
    out = run_case("run_shows_progress_and_snackbar", script)
    assert out["during"] == {"hidden": False, "indet": True}
    assert out["after"]["hidden"] is True
    assert out["snackbar"] == "Done"
    assert out["role"] == "status"
    assert out["banner"] is True


@pytest.mark.parametrize("script", MODERN)
def test_a_run_error_keeps_an_inline_banner_with_retry(script):
    out = run_case("run_error_stays_in_the_banner_with_retry", script)
    assert out["hidden"] is False
    assert out["text"] == "boom"
    assert out["retry"] == "Retry"
    assert out["after"] == out["starts"] + 1


@pytest.mark.parametrize("script", MODERN)
def test_a_catalogue_failure_lands_in_an_inline_banner_with_retry(script):
    out = run_case("catalogue_shows_progress_and_error_banner", script)
    assert out["progressHidden"] is True
    assert out["bannerHidden"] is False
    assert out["bannerText"] == "Catalogue not reachable: No connection to the server."
    assert out["retry"] == "Reload catalogue"


@pytest.mark.parametrize("script", SCRIPTS)
def test_no_raw_key_shows_before_the_first_state(script):
    out = run_case("no_raw_key_before_the_first_state", script)
    assert out["labelsBeforeState"] == "English"
    assert out["runningBeforeState"] == ""


@pytest.mark.parametrize("script", MODERN)
def test_the_simple_view_switch_marks_the_body_and_saves(script):
    out = run_case("simple_view_toggles_and_persists", script)
    assert out["on"] is True
    assert out["off"] is False
    assert out["calls"] == ["simple_view:true"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_watcher_polls_and_reloads_a_changed_tool_ui(script):
    out = run_case("watcher_reloads_the_tool_ui_on_change", script)
    assert out["polled"] is True
    assert out["toolUi"] >= 2


@pytest.mark.parametrize("script", ("window.js",))
def test_the_legacy_catalogue_offers_retry_on_error_and_empty(script):
    out = run_case("catalogue_empty_offers_a_retry_button", script)
    assert out["label"] == "Retry"
    assert out["reads"] == 2
    assert "No tools in the catalogue." in out["empty"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_simple_view_from_state_marks_the_body_and_can_be_left(script):
    out = run_case("simple_view_from_state_marks_the_body", script)
    assert out["on"] is True
    assert out["offShown"] is True
    assert out["after"] is False
    assert out["calls"] == ["simple_view:false"]
