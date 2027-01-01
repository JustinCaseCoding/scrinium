"""Run scrinium/settings.js in node with a minimal DOM.

Checks what the settings page does after its buttons are clicked: one row per
tool despite the duplicate own_tools entry, a confirmation dialog before a
removal, and a reload after toggling or switching the language. Skipped when
node is not on PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "tests", "settings_harness.js")

NODE = shutil.which("node") or shutil.which("nodejs")


def run_case(name: str):
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, HARNESS, name], capture_output=True,
                          text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_every_tool_renders_as_one_row_with_toggle_and_remove():
    out = run_case("one_row_per_tool_with_toggle_and_confirmed_remove")
    rows = out["before"]
    assert len(rows) == 1, rows
    assert [b["text"] for b in rows[0]["buttons"]] == ["On", "Remove"]
    assert rows[0]["buttons"][0]["pressed"] == "true"


def test_removing_a_tool_asks_first_and_only_deletes_after_yes():
    out = run_case("one_row_per_tool_with_toggle_and_confirmed_remove")
    assert out["shown"] == "alertdialog"
    assert out["notRemovedYet"] == []
    assert out["cancelled"] == "closed"
    assert out["after"] == ["remove:/cfg/tools/alpha"]
    assert out["boxAfter"] == "closed"


def test_toggling_a_tool_reloads_the_list():
    out = run_case("toggle_marks_pressed_state")
    assert out["calls"] == ["read", "toggle:alpha:false", "read"]


def test_switching_the_language_reloads_and_keeps_the_document_language():
    out = run_case("language_switch_reloads_the_page")
    assert out["picked"] == {"current": "en"}
    assert out["calls"] == ["read", "lang:de", "read"]
    assert out["lang"] == "de"
