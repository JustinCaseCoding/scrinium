import importlib
import sys

import scrinium
import scrinium.launcher
import scrinium.window


def test_package_entry_goes_through_the_launcher():
    mod = importlib.import_module("scrinium.__main__")
    assert mod.main is scrinium.launcher.main


def test_bare_package_call_prints_the_help(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["scrinium"])
    assert scrinium.launcher.main() == 0
    assert "scrinium run [dry]" in capsys.readouterr().out


def test_launcher_without_flags_opens_the_window(monkeypatch):
    opened = []
    monkeypatch.setattr(sys, "argv", ["scrinium"])
    monkeypatch.setattr(
        scrinium.window, "start", lambda *a, **k: opened.append(True) or 0
    )
    assert scrinium.launcher.main(gui_when_bare=True) == 0
    assert opened
