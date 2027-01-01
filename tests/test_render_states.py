"""Render checks for the window states (issue #88).

The probe reads the real stylesheets and reports the layout facts: the start
button stays visible, the rail, library and stage never overlap, the focus ring
is drawn outside the box and never clipped, and no text drops below 13 px. It
runs on every supported size, theme and zoom level without opening a window.

The screenshots are produced by the ``render`` job in ``ci.yml`` with headless
Chromium and uploaded as CI artifacts; the repository keeps no binaries.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.path.join(ROOT, "tests", "render_probe.js")
NODE = shutil.which("node") or shutil.which("nodejs")

SIZES = ("1280x820", "900x620")
THEMES = ("light", "dark", "system")
ZOOMS = ("100", "200")
STATES = ("tools", "empty", "long", "error", "catalogue", "settings")


def probe(scenario: str, size: str = "1280x820", theme: str = "light", zoom: str = "100") -> dict:
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, PROBE, scenario, size, theme, zoom],
                          capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("scenario", STATES)
def test_the_window_state_renders_without_overlap(scenario, size):
    out = probe(scenario, size)
    assert out["overlaps"] == [], f"{scenario} at {size} overlaps: {out['overlaps']}"
    assert out["themeSurface"] == "#fdf8fd"
    assert out["lightPrimary"] == "#6750a4"
    assert out["scenario"] == scenario


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("zoom", ZOOMS)
def test_the_start_button_is_visible_in_the_tool_states(size, zoom):
    out = probe("tools", size, "light", zoom)
    assert out["startVisible"] is True
    assert out["stageWidth"] >= 360, out
    assert out["emptyState"] is False


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("size", SIZES)
def test_the_theme_and_zoom_states_keep_the_ring_visible(theme, size):
    out = probe("tools", size, theme, "200")
    assert out["focusRing"] is True, "the focus ring is missing or not a state layer"
    assert out["ringNotClipped"] is True, "the focus ring is clipped by the button overflow"
    assert out["textNotClipped"] is True, "a text size below 13 px is declared"
    assert out["scale"] == 2


@pytest.mark.parametrize("theme", ("light", "dark"))
def test_the_theme_switches_the_surface_roles(theme):
    out = probe("tools", "1280x820", theme, "100")
    expected = "#141218" if theme == "dark" else "#fdf8fd"
    assert out["themeSurface"] == expected
    assert out["darkSurface"] == "#141218"
    assert out["themePrimary"] == ("#d0bcff" if theme == "dark" else "#6750a4")


def test_the_long_preview_and_the_error_state_use_their_own_views():
    long_out = probe("long")
    err_out = probe("error")
    assert long_out["longPreview"] is True
    assert err_out["errorState"] is True
    assert long_out["overlaps"] == [] and err_out["overlaps"] == []


def test_the_catalogue_loading_and_settings_states_are_covered():
    cat = probe("catalogue")
    settings = probe("settings")
    assert cat["catalogueLoading"] is True
    assert settings["settings"] is True
    assert cat["overlaps"] == [] and settings["overlaps"] == []


def test_ci_produces_screenshots_with_headless_chromium_and_uploads_them():
    """Screenshots are CI artifacts: the workflow runs a browser headlessly and
    uploads the images, the repository carries no binary screenshots for this."""
    import yaml

    workflow = yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows", "ci.yml"),
                                   encoding="utf-8"))
    jobs = workflow.get("jobs", {})
    assert "render" in jobs, "no render job in ci"
    job = jobs["render"]
    text = "\n".join(step.get("run", "") for step in job.get("steps", []))
    assert "playwright" in text or "chrome" in text.lower() or "chromium" in text.lower(), \
        "the render job never launches a headless browser"
    assert "--headless" in text or "HEADLESS" in text.upper() or "headless" in text.lower()
    assert "render_probe.js" in text or "render_check.mjs" in text
    paths = ""
    for step in job.get("steps", []):
        if str(step.get("uses", "")).startswith("actions/upload-artifact"):
            paths = str(step.get("with", {}).get("path", ""))
    assert "png" in paths.lower() or "screenshots" in paths.lower(), \
        "the screenshots are not uploaded as an artifact"
