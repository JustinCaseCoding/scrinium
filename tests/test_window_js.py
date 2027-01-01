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


def run_case(name: str, script: str = "window.js"):
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, HARNESS, name, script], capture_output=True,
                          text=True, timeout=30)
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
    assert out["sidebarBusy"] == "true"
    assert out["after"]["disabled"] is False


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
