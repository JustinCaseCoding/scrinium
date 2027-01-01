"""Headless contrast guard for the modern Material 3 settings view.

Runs the real page in a headless Chromium over CDP (tests/contrast_harness.mjs)
and reads the computed colour of every visible text element against its
effective background. Catches the class of bug where the settings labels and
hints stay blank (empty data-i18n spans when pywebview's API is blocked) or
are painted in the same colour as the surface, in light and dark theme, with
the default palette and a custom accent.

Skipped when node or chromium is not on PATH.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HARNESS = os.path.join(ROOT, "tests", "contrast_harness.mjs")
NODE = shutil.which("node") or shutil.which("nodejs")


def _have_chromium() -> bool:
    if os.environ.get("CHROME_BIN"):
        return os.path.isfile(os.environ["CHROME_BIN"])
    tools = os.path.join(os.path.expanduser("~"), ".hermes", "tools")
    if os.path.isdir(tools):
        for name in os.listdir(tools):
            if name.startswith("chromium-"):
                for sub in ("chrome-linux64", "chrome-linux"):
                    if os.path.isfile(os.path.join(tools, name, sub, "chrome")):
                        return True
    return any(shutil.which(b) for b in ("chromium", "chromium-browser", "google-chrome"))


def run(scenario: str = "settings", theme: str = "light", accent: str = "",
        env: dict | None = None) -> dict:
    if not NODE:
        pytest.skip("node is not installed")
    if not _have_chromium():
        pytest.skip("chromium is not installed")
    proc = subprocess.run([NODE, HARNESS, scenario, theme, accent],
                          capture_output=True, text=True, encoding="utf-8", timeout=90,
                          env={**os.environ, **(env or {})})
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


@pytest.mark.parametrize("theme", ("light", "dark"))
def test_settings_labels_and_hints_are_not_blank(theme):
    """The settings rows must carry their text, not just the icons."""
    out = run("settings", theme)
    assert out["count"] > 20, out
    assert out["emptyLabels"] == [], out["emptyLabels"]


@pytest.mark.parametrize("theme", ("light", "dark"))
@pytest.mark.parametrize("accent", ("", "#0b57d0"))
def test_settings_text_keeps_contrast_against_its_surface(theme, accent):
    """No label or hint may be painted in the surface colour (or close to it)."""
    out = run("settings", theme, accent)
    assert out["lowContrast"] == [], out["lowContrast"]
    assert out["minRatio"] >= 3, out["minRatio"]


def test_settings_labels_use_the_theme_on_surface_roles():
    """The label spans must resolve to the on-surface and on-surface-variant
    roles, never the light surface white on a light card."""
    light = run("settings", "light")
    dark = run("settings", "dark")
    assert light["surface"] == "#fdf8fd"
    assert dark["surface"] == "#141218"
    for item in light["lowContrast"] + dark["lowContrast"]:
        assert item["color"] != item["bg"], item


def test_the_guard_catches_blank_labels_when_the_api_is_blocked():
    """Negative check: with window.pywebview.api empty (what the old CSP did
    in WebKitGTK) the settings labels are blank and the guard must see it."""
    out = run("settings", "light", env={"CONTRAST_BREAK_API": "1"})
    assert out["emptyLabels"], "the guard missed blank settings labels"


def test_every_page_allows_the_pywebview_eval_bridge():
    """The strict policy stays (no 'unsafe-inline'), but 'unsafe-eval' must be
    there for pywebview's new Function API, or WebKitGTK leaves all labels blank."""
    for name in ("window.html", "settings.html", "modern_ui/window.html"):
        html = open(os.path.join(ROOT, "scrinium", name), encoding="utf-8").read()
        meta = [line for line in html.splitlines() if "Content-Security-Policy" in line][0]
        assert "script-src 'self' 'unsafe-eval'" in meta, (name, meta)
        assert "unsafe-inline" not in meta.split("script-src")[1].split(";")[0], name
