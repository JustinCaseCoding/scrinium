"""The app icon: shipped bytes, the window hand-off, and the desktop entry."""

from __future__ import annotations

import inspect
import os
import struct
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRINIUM = os.path.join(ROOT, "scrinium")


def _png_size(path: str) -> tuple:
    with open(path, "rb") as fh:
        head = fh.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a png"
    return struct.unpack(">II", head[16:24])


def _ico_sizes(path: str) -> list:
    with open(path, "rb") as fh:
        head = fh.read(6)
        reserved, kind, count = struct.unpack("<HHH", head)
        assert (reserved, kind) == (0, 1), f"{path} is not an ico"
        sizes = []
        for _ in range(count):
            entry = fh.read(16)
            width, height = entry[0], entry[1]
            sizes.append((width or 256, height or 256))
    return sizes


def test_the_icon_assets_are_readable():
    png = os.path.join(ROOT, "assets", "scrinium.png")
    ico = os.path.join(ROOT, "assets", "scrinium.ico")
    svg = os.path.join(ROOT, "assets", "scrinium.svg")
    assert os.path.isfile(svg), "the svg master is gone"
    assert _png_size(png) == (512, 512), f"preview is {_png_size(png)}"
    sizes = _ico_sizes(ico)
    assert sizes[0] == (16, 16) and sizes[-1] == (256, 256), sizes
    assert len(sizes) == 7, f"expected seven sizes, got {sizes}"


def test_the_package_ships_a_small_icon():
    """The window asks for an icon at runtime, so the wheel carries one."""
    shipped = os.path.join(SCRINIUM, "scrinium.png")
    assert os.path.isfile(shipped), "scrinium/scrinium.png is missing"
    assert _png_size(shipped) == (256, 256), _png_size(shipped)
    with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as fh:
        pyproject = fh.read()
    assert '"*.png"' in pyproject, (
        "package-data drops the icon, so an installed scrinium has no window icon")


def test_the_window_hands_the_icon_to_pywebview(monkeypatch):
    from scrinium import window

    seen = {}
    fake = types.ModuleType("webview")
    fake.create_window = lambda *a, **k: types.SimpleNamespace()
    fake.start = lambda *a, **k: seen.update(k)
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setattr(window, "_bg_color", lambda: "#000000")
    monkeypatch.setattr(window, "_center", lambda w, h: (0, 0))

    assert window.start(focus=False) == 0
    icon = seen.get("icon", "")
    assert os.path.isfile(icon), f"pywebview got no icon ({icon!r})"
    assert icon.endswith("scrinium.ico" if sys.platform == "win32" else "scrinium.png")


def test_the_windows_window_only_takes_an_ico(monkeypatch):
    from scrinium import window

    seen = {}
    fake = types.ModuleType("webview")
    fake.create_window = lambda *a, **k: types.SimpleNamespace()
    fake.start = lambda *a, **k: seen.update(k)
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setattr(window, "_bg_color", lambda: "#000000")
    monkeypatch.setattr(window, "_center", lambda w, h: (0, 0))
    monkeypatch.setattr(window, "webview2_present", lambda: True)
    monkeypatch.setattr(sys, "platform", "win32")

    assert window.start(focus=False) == 0
    icon = seen.get("icon", "")
    assert icon.endswith(".ico"), f"winforms only loads ico files ({icon!r})"


def test_the_installer_writes_a_desktop_entry():
    with open(os.path.join(ROOT, "scripts", "install.sh"), encoding="utf-8") as fh:
        script = fh.read()
    assert "hicolor" in script, "the icon never reaches the icon theme"
    assert 'Icon=$APP' in script, "the desktop entry has no icon line"
    assert "applications" in script, "no desktop entry is written"
    assert script.count("$ENTRY") >= 3, "the entry is written but never removed"


def test_the_rounded_corners_match_the_page_colour():
    from scrinium import window

    source = inspect.getsource(window._round)
    assert "background-color: %s" in source, "the window keeps a foreign colour"
    assert '_bg_color()' in source, "the corner ring shows the theme's grey"
    assert "border-radius: 16px" in source, "the window has no radius"
    page = open(os.path.join(ROOT, "scrinium", "window.html"), encoding="utf-8").read()
    assert window._bg_color() in page, "window and page use different surface colours"


def test_the_installer_lets_linux_see_pygobject():
    """gtk comes from the distro, so the venv must see the system site packages."""
    with open(os.path.join(ROOT, "scripts", "install.sh"), encoding="utf-8") as fh:
        script = fh.read()
    assert "--system-site-packages" in script, (
        "without it the installed venv cannot import gi and 'scrinium window' dies")
    assert 'import gi' in script, "the installer never checks that gtk actually works"
