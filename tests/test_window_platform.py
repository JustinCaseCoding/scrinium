"""Windows corners: no transparent host, page colour from the theme, dwm round."""

from __future__ import annotations

import sys

from scrinium import window


def test_transparent_only_off_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert window.transparent_needed() is True
    monkeypatch.setattr(sys, "platform", "win32")
    assert window.transparent_needed() is False


def test_windows_bg_follows_apps_use_light_theme(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(window, "_windows_light", lambda: True)
    assert window._bg_color() == "#FDF8FD"
    monkeypatch.setattr(window, "_windows_light", lambda: False)
    assert window._bg_color() == "#141218"


def test_round_windows_is_a_noop_elsewhere(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert window._round_windows() == 0


def test_pages_paint_the_corner_on_windows():
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("window.html", "settings.html"):
        html = open(os.path.join(root, "scrinium", name), encoding="utf-8").read()
        script = open(os.path.join(root, "scrinium", "win32.js"), encoding="utf-8").read()
        assert 'src="win32.js"' in html
        assert 'classList.add("win32")' in script
        assert "html.win32.dark" in html
