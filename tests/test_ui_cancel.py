"""Cancel and progress reach a tool started from the console or the window run button."""

from __future__ import annotations

import json
import threading

from scrinium import bridge, console_history, runner, services


def _tool(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg))
    folder = cfg / "scrinium" / "tools" / "stoppable"
    folder.mkdir(parents=True)
    (folder / "tool.json").write_text(json.dumps(
        {"id": "stoppable", "name": "Stoppable", "version": "1.0.0"}), encoding="utf-8")
    (folder / "__init__.py").write_text(
        "import threading\n"
        "ENTERED = threading.Event()\n"
        "def start(cancelled=None):\n"
        "    ENTERED.set()\n"
        "    while not (cancelled and cancelled()):\n"
        "        threading.Event().wait(0.01)\n"
        "    return {'text': 'was cancelled'}\n", encoding="utf-8")
    return folder, runner.load("stoppable")


def test_console_run_reaches_the_cancel_callback(tmp_path, monkeypatch):
    folder, loaded = _tool(tmp_path, monkeypatch)
    assert loaded is not None and loaded.module is not None
    console_history.clear()
    results = {}
    thread = threading.Thread(
        target=lambda: results.update(bridge.console_command("stoppable", "run", [], {})))
    thread.start()
    assert loaded.module.ENTERED.wait(5)
    assert bridge.cancel_tool()["cancelling"] is True
    thread.join(5)
    assert not thread.is_alive()
    assert "cancelled" in (results.get("text") or "")
    assert services.request_cancel() is False
    console_history.clear()


def test_a_finished_run_clears_the_cancel_flag(tmp_path, monkeypatch):
    folder, loaded = _tool(tmp_path, monkeypatch)
    # the tool returns at once when cancel is asked before the loop
    (folder / "__init__.py").write_text(
        "def start(cancelled=None):\n"
        "    return {'text': 'quick'}\n", encoding="utf-8")
    loaded = runner.reload("stoppable") if hasattr(runner, "reload") else runner.load("stoppable")
    out = bridge.console_command("stoppable", "run", [], {})
    assert out["ok"] is True
    assert out["text"] == "quick"
    assert services.request_cancel() is False
    console_history.clear()
