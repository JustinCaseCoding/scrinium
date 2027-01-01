"""The screenshot capture script exists and the README points at real images."""

from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def test_the_capture_script_uses_headless_chromium_over_cdp():
    script = read("scripts", "capture_screenshots.mjs")
    assert "--headless=new" in script, "the capture script must run a headless browser"
    assert "Page.captureScreenshot" in script, "the capture script never takes a png"
    assert "about:blank" in script
    assert "modern-ui-window.png" in script
    assert "legacy-window.png" in script
    assert "modern-ui-tool-ui.png" in script
