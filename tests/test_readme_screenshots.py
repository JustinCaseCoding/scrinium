"""The README screenshots are real files and every referenced image is captioned.

Issue #107 asks for current screenshots of the Material window, settings with
the interface switch and the updater card, the menu, the colour picker, the
legacy window and settings, and a tool UI example, each with a caption.
"""

from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


EXPECTED = (
    "modern-ui-window.png",
    "modern-ui-settings.png",
    "modern-ui-settings-update.png",
    "modern-ui-menu.png",
    "modern-ui-color.png",
    "modern-ui-tool-ui.png",
    "legacy-window.png",
    "legacy-settings-update.png",
    "legacy-settings-installed.png",
)


def test_every_expected_screenshot_exists_and_is_a_png():
    for name in EXPECTED:
        path = os.path.join(ROOT, "docs", "screenshots", name)
        assert os.path.isfile(path), f"missing screenshot {name}"
        with open(path, "rb") as fh:
            assert fh.read(8) == b"\x89PNG\r\n\x1a\n", f"{name} is not a png"
        assert os.path.getsize(path) > 10000, f"{name} looks empty"


def test_the_readme_embeds_every_screenshot_with_a_caption():
    text = read("README.md")
    links = re.findall(r"!\[([^\]]*)\]\((docs/screenshots/[^)]+)\)", text)
    names = [os.path.basename(target) for _, target in links]
    for name in EXPECTED:
        assert name in names, f"README.md never shows {name}"
    for alt, target in links:
        assert alt.strip(), f"{target} has no alt text"
        assert os.path.isfile(os.path.join(ROOT, target)), (
            f"README.md points at a missing screenshot: {target}")
    for alt, _ in links:
        if "legacy" in alt or "Material" in alt or "Color" in alt or "Colour" in alt:
            assert len(alt) > 12, f"caption too short to describe the image: {alt!r}"


def test_the_readme_tells_how_to_regenerate_the_screenshots():
    text = read("README.md")
    assert "scripts/capture_screenshots.mjs" in text
