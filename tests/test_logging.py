"""Errors that used to disappear: every silent handler now leaves a log line."""

from __future__ import annotations

import ast
import logging
import os
import sys

import pytest

from scrinium import bridge, cli, i18n, launcher, updater

SCRINIUM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "scrinium")


def test_refresh_logs_a_failing_window(caplog):
    class BrokenWindow:
        def evaluate_js(self, _script):
            raise RuntimeError("webview gone")

    bridge.set_window(BrokenWindow())
    try:
        with caplog.at_level(logging.ERROR, logger="scrinium.bridge"):
            bridge.refresh()
    finally:
        bridge.set_window(None)
    assert any(r.exc_info for r in caplog.records)
    assert "refresh" in caplog.text and "webview gone" in caplog.text


def test_preview_crash_keeps_the_trace_in_the_log(caplog, monkeypatch):
    class Tool:
        id = "demotool"
        module = None

    def broken():
        raise ValueError("preview boom")

    class Module:
        preview = staticmethod(broken)

    tool = Tool()
    tool.module = Module()
    monkeypatch.setattr(bridge.core, "find_tools", lambda *a, **k: [tool])
    monkeypatch.setattr(bridge, "_is_enabled", lambda _tool: True)
    with caplog.at_level(logging.ERROR, logger="scrinium.bridge"):
        out = bridge.preview("demotool")
    assert out["error"] == "preview boom"
    assert "preview boom" in caplog.text
    assert any(r.exc_info for r in caplog.records)


def test_unreadable_manifest_is_logged_not_swallowed(caplog, tmp_path):
    broken = tmp_path / "tool.json"
    broken.write_text("{not json", encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger="scrinium.bridge"):
        assert bridge._manifest(str(tmp_path)) == {}
    assert "unreadable" in caplog.text


def test_unreadable_language_table_is_logged(caplog, tmp_path):
    bad = tmp_path / "xx.py"
    bad.write_text("raise ImportError('no table')\n", encoding="utf-8")
    with caplog.at_level(logging.ERROR, logger="scrinium.i18n"):
        assert i18n._read(str(bad), "_scrinium_texts_xx") == {}
    assert "no table" in caplog.text


def test_updater_cache_write_failure_is_logged(caplog, tmp_path, monkeypatch):
    def refuse(_path, _data):
        raise PermissionError("read only")

    monkeypatch.setattr(updater, "atomic_write_json", refuse)
    with caplog.at_level(logging.ERROR, logger="scrinium.updater"):
        updater.write_cache(str(tmp_path), {"tag": "1.0.0"})
    assert "read only" in caplog.text


def test_console_output_failure_is_logged(caplog, monkeypatch):
    class BrokenStream:
        encoding = "utf-8"

        def write(self, _text):
            raise OSError("pipe closed")

        def flush(self):
            raise OSError("pipe closed")

    monkeypatch.setattr(sys, "stdout", BrokenStream())
    with caplog.at_level(logging.ERROR, logger="scrinium.cli"):
        cli.out("hello")
    assert "pipe closed" in caplog.text


def test_launcher_logs_no_log_file(capsys, monkeypatch):
    def refuse():
        raise OSError("config dir not writable")

    monkeypatch.setattr("scrinium.settings.config_dir", refuse)
    monkeypatch.setattr(launcher, "_BASE_LOG", None)
    launcher._setup_logging()
    assert "no log file" in capsys.readouterr().err


def _silent_broad_handlers(path: str) -> list[int]:
    """`except Exception: pass` swallows a crash; a narrow OSError may."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ExceptHandler):
            continue
        if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
            lines.append(node.lineno)
    source = open(path, encoding="utf-8").read().splitlines()
    return [line for line in lines
            if "except Exception" in source[line - 1].split("#")[0]
            or "except:" in source[line - 1].split("#")[0]]


def test_no_module_swallows_an_exception_with_a_bare_pass():
    """A silent `except Exception: pass` hides a crash; log it instead."""
    offenders = {}
    for name in sorted(os.listdir(SCRINIUM)):
        if not name.endswith(".py"):
            continue
        found = _silent_broad_handlers(os.path.join(SCRINIUM, name))
        if found:
            offenders[name] = found
    assert not offenders, (
        f"silent except Exception: pass in {offenders}; log the error instead")
