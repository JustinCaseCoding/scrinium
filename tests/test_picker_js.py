"""Run scrinium/picker.js in node with a minimal DOM.

Checks what only a live DOM shows: the picker is a real dialog opened with
showModal(), focus stays inside it, and it returns focus to the button that
opened it. Skipped when node is not on PATH.
"""

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "tests", "picker_harness.js")

NODE = shutil.which("node") or shutil.which("nodejs")


@pytest.fixture(scope="module")
def picker():
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, HARNESS], capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_the_picker_opens_as_a_modal_dialog(picker):
    assert picker["tag"] == "DIALOG"
    assert picker["modal"] is True
    assert picker["role"] == "dialog"
    assert picker["ariaModal"] == "true"
    assert picker["labelledby"] == "pickerTitle"


def test_focus_starts_inside_the_dialog(picker):
    assert picker["focusInDialog"] is True
    assert picker["focusAt"] == "pickerUpBtn"


def test_entries_use_svg_glyphs_and_mark_the_selected_file(picker):
    assert picker["rowCount"] == 1
    assert picker["rowGlyph"] == "svg"
    assert picker["fileCount"] == 1
    assert picker["selected"] == "true"
    assert picker["installEnabled"] is True


def test_installing_asks_before_any_code_is_unpacked(picker):
    """The confirm dialog comes first; install only runs after it."""
    assert picker["confirmTag"] == "DIALOG"
    assert picker["confirmModal"] is True
    assert picker["confirmRole"] == "dialog"
    assert picker["confirmTitle"] == "Q"
    assert "WARN" in picker["confirmWarning"]
    assert picker["confirmRows"] == "N,V,AU,ID,S"
    assert picker["confirmValue"] == "Demo"
    assert picker["installBeforeConfirm"] is False
    assert picker["cancelFocused"] is True


def test_installing_closes_the_dialog_and_returns_focus(picker):
    assert picker["closed"] is True
    assert picker["confirmClosed"] is True
    assert picker["focusBack"] is True
    assert picker["done"] == 1
    assert picker["calls"] == "browse,browse,details,install:confirmed"


def test_a_catalogue_row_shows_details_before_it_installs(picker):
    assert picker["catalogConfirmShown"] is True
    assert picker["catalogTitle"] == "Q"
    assert "WARN" in picker["catalogWarning"]
    assert picker["catalogRows"] == "N,V,AU,ID,S,CS,P"
    assert picker["catalogInstallBeforeConfirm"] is False
    assert picker["catalogClosed"] is True
    assert picker["catalogCalls"].endswith("catalog:demo:confirmed")


def test_a_refused_replace_asks_again_with_replace_wording(picker):
    assert picker["replaceReShown"] is True
    assert picker["replaceTitle"] == "RQ"
    assert picker["replaceButton"] == "RG"
    assert picker["replaceClosed"] is True
    assert picker["replaceCalls"] == "replace:demo:true,replace:demo:true"


def test_the_menu_has_roles_and_marks_the_current_choice(picker):
    assert picker["menuRole"] == "menu"
    assert picker["menuLabel"] == "Options"
    assert picker["anchorExpanded"] == "true"
    assert picker["itemRoles"] == "menuitemradio,menuitemradio,menuitem"
    assert picker["checked"] == "false,true,"
    assert picker["selectedFocus"] == "true"


def test_arrow_keys_move_through_the_menu(picker):
    assert picker["afterDown"] == "Uninstall"
    assert picker["afterSecondDown"] == "Active"
    assert picker["afterHome"] == "Active"


def test_escape_closes_the_menu_and_returns_focus(picker):
    assert picker["menuClosed"] is True
    assert picker["focusBackToAnchor"] is True
    assert picker["anchorCollapsed"] == "false"
