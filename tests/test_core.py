"""The Scrinium core: finds tools without knowing them.

The most important test here is `test_finds_unknown_tool`: the core
loads a tool it did not know when it was written. If that works, every
future tool can simply arrive as a folder.
"""
from __future__ import annotations
import json
import logging
import os
import sys
import threading
import time
import types
import pytest
from scrinium import bridge, core, settings

def test_base_dir_is_program_dir():
    base = core.base_dir()
    assert os.path.isdir(base)
    assert os.path.isfile(os.path.join(base, 'scrinium', 'core.py'))

def test_tools_dir_is_the_config_install_root(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    tools = core.tools_dir()
    expected = os.path.join(str(tmp_path), "scrinium", "tools")
    assert os.path.normcase(tools) == os.path.normcase(expected)
    assert os.path.isdir(tools)


def test_tools_dir_created_if_missing(tmp_path):
    target = tmp_path / 'empty'
    assert not target.exists()
    os.makedirs(target)
    assert core.find_tools(str(target)) == []

def _tool(folder: str, content: str, filename: str='__init__.py') -> None:
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, filename), 'w', encoding='utf-8') as fh:
        fh.write(content)
GOOD_TOOL = '\nNAME = "Testtool"\n\ndef check():\n    return True, ""\n\ndef start():\n    return {"text": "done", "actions": [], "data": {}}\n'


def test_finds_a_hand_copied_tool_in_the_config_root(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    _tool(str(tmp_path / "scrinium" / "tools" / "_hand"), GOOD_TOOL)
    assert [tool.id for tool in core.find_tools()] == ["hand"]


def test_no_tools_returns_empty(tmp_path):
    assert core.find_tools(str(tmp_path)) == []

def test_folder_without_init_is_not_a_tool(tmp_path):
    (tmp_path / 'note.txt').write_text('not a tool', encoding='utf-8')
    (tmp_path / 'bild.jpg').write_bytes(b'x')
    _tool(str(tmp_path / '_empty'), "NAME = 'x'\n", filename='README.md')
    assert core.find_tools(str(tmp_path)) == []

def test_pycache_ignored(tmp_path):
    _tool(str(tmp_path / '__pycache__'), GOOD_TOOL)
    _tool(str(tmp_path / '.git'), GOOD_TOOL)
    assert core.find_tools(str(tmp_path)) == []


def test_old_backup_folders_ignored(tmp_path):
    """A leftover `.old` from a package swap is not a second tool."""
    _tool(str(tmp_path / 'hand'), GOOD_TOOL)
    _tool(str(tmp_path / 'hand.old'), GOOD_TOOL)
    _tool(str(tmp_path / 'other.old'), GOOD_TOOL)
    found = core.find_tools(str(tmp_path))
    assert [tool.id for tool in found] == ['hand']

def test_finds_unknown_tool(tmp_path):
    """The core loads something it knew nothing about when it was written."""
    _tool(str(tmp_path / '_invented'), GOOD_TOOL)
    ws = core.find_tools(str(tmp_path))
    assert len(ws) == 1
    w = ws[0]
    assert w.name == 'Testtool'
    assert not w.error
    assert w.id == 'invented'
    assert w.folder == str(tmp_path / '_invented')

def test_sorted_by_name(tmp_path):
    _tool(str(tmp_path / '_zebra'), 'NAME = "Zebra"\nBETA=False\ndef start(): return {"text":"x"}\n')
    _tool(str(tmp_path / '_anton'), 'NAME = "Anton"\nBETA=False\ndef start(): return {"text":"x"}\n')
    assert [w.name for w in core.find_tools(str(tmp_path))] == ['Anton', 'Zebra']

def test_broken_tool_is_reported(tmp_path):
    _tool(str(tmp_path / '_broken'), 'this is not python(((')
    ws = core.find_tools(str(tmp_path))
    assert len(ws) == 1
    assert ws[0].error, 'a broken tool must report an error'

def test_start_without_text_is_error(tmp_path):
    _tool(str(tmp_path / '_emptytext'), 'NAME = "empty"\ndef start(): return {}\n')
    w = core.find_tools(str(tmp_path))[0]
    assert w.start()['error'] is True

def test_start_with_wrong_type_is_error(tmp_path):
    _tool(str(tmp_path / '_wrong'), 'NAME = "wrong"\ndef start(): return "not a dict"\n')
    w = core.find_tools(str(tmp_path))[0]
    assert w.start()['error'] is True

def test_crash_is_reported(tmp_path):
    _tool(str(tmp_path / '_crash'), 'NAME = "crash"\ndef start(): raise RuntimeError("broken")\n')
    w = core.find_tools(str(tmp_path))[0]
    result = w.start()
    assert result['error'] is True
    assert 'broken' in result['text']

def test_tool_without_start_reported(tmp_path):
    _tool(str(tmp_path / '_nameonly'), 'NAME = "nur name"\n')
    w = core.find_tools(str(tmp_path))[0]
    assert w.start()['error'] is True

def test_check_optional(tmp_path):
    _tool(str(tmp_path / '_nocheck'), 'NAME = "ohne check"\ndef start(): return {"text":"x"}\n')
    w = core.find_tools(str(tmp_path))[0]
    assert w.check() == (True, '')

def test_check_may_block(tmp_path):
    _tool(str(tmp_path / '_blocked'), 'NAME = "closed"\ndef check(): return False, "no access"\ndef start(): return {"text":"x"}\n')
    w = core.find_tools(str(tmp_path))[0]
    ok, reason = w.check()
    assert ok is False and 'no access' in reason

def test_check_without_reason(tmp_path):
    _tool(str(tmp_path / '_bool'), 'NAME = "b"\ndef check(): return True\ndef start(): return {"text":"x"}\n')
    assert core.find_tools(str(tmp_path))[0].check()[0] is True

def test_check_does_not_crash(tmp_path):
    _tool(str(tmp_path / '_crash2'), 'NAME = "a"\ndef check(): raise RuntimeError("peng")\ndef start(): return {"text":"x"}\n')
    ok, reason = core.find_tools(str(tmp_path))[0].check()
    assert ok is False and 'crashed' in reason

def test_minimal_return_is_enough(tmp_path):
    _tool(str(tmp_path / '_mini'), 'NAME = "mini"\ndef start(): return {"text":"ok"}\n')
    r = core.find_tools(str(tmp_path))[0].start()
    assert r['text'] == 'ok'
    assert r['actions'] == []
    assert r['data'] == {}
    assert r['error'] is False

def test_broken_actions_dropped(tmp_path):
    _tool(str(tmp_path / '_actions'), 'NAME = "a"\ndef start(): return {"text":"x", "actions": ["just a string", ("ok", 1)]}\n')
    r = core.find_tools(str(tmp_path))[0].start()
    assert r['actions'] == [('ok', 1)], r['actions']

def test_data_must_be_dict(tmp_path):
    _tool(str(tmp_path / '_data'), 'NAME = "d"\ndef start(): return {"text":"x", "data": "not a dict"}\n')
    assert core.find_tools(str(tmp_path))[0].start()['data'] == {}

def test_result_always_complete(tmp_path):
    _tool(str(tmp_path / '_full'), GOOD_TOOL)
    r = core.find_tools(str(tmp_path))[0].start()
    assert set(r) == {'text', 'actions', 'data', 'error'}


def test_crash_keeps_the_whole_traceback(tmp_path):
    _tool(str(tmp_path / '_deepcrash'),
          'NAME = "deep"\n'
          'def inner():\n    raise ValueError("deep boom")\n'
          'def start():\n    return inner()\n')
    w = core.find_tools(str(tmp_path))[0]
    result = w.start()
    assert result['error'] is True
    assert 'deep boom' in result['text']
    assert 'Traceback (most recent call last)' in result['trace']
    assert 'in inner' in result['trace'] and 'in start' in result['trace']


def test_crash_is_logged_with_the_traceback(tmp_path, caplog):
    _tool(str(tmp_path / '_logcrash'),
          'NAME = "logcrash"\ndef start(): raise RuntimeError("logged boom")\n')
    w = core.find_tools(str(tmp_path))[0]
    with caplog.at_level(logging.ERROR, logger='scrinium.core'):
        w.start()
    record = next(r for r in caplog.records if 'logcrash' in r.getMessage())
    assert record.levelno == logging.ERROR
    assert record.exc_info is not None
    assert 'logged boom' in caplog.text


def test_check_crash_is_logged(tmp_path, caplog):
    _tool(str(tmp_path / '_logcheck'),
          'NAME = "logcheck"\ndef check(): raise RuntimeError("check boom")\n'
          'def start(): return {"text": "x"}\n')
    w = core.find_tools(str(tmp_path))[0]
    with caplog.at_level(logging.ERROR, logger='scrinium.core'):
        ok, _reason = w.check()
    assert ok is False
    assert 'check boom' in caplog.text


def test_broken_import_is_logged(tmp_path, caplog):
    _tool(str(tmp_path / '_badimport'), 'NAME = "bad"\nraise ImportError("no dep")\n')
    with caplog.at_level(logging.ERROR, logger='scrinium.core'):
        w = core.find_tools(str(tmp_path))[0]
    assert w.error and 'no dep' in w.error
    assert 'did not load' in caplog.text


@pytest.fixture()
def config_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    core._CACHE.clear()
    yield tmp_path / "cfg"
    core._CACHE.clear()


def install_tool(root, ident, source, manifest=None, extra=None):
    folder = os.path.join(str(root), ident)
    os.makedirs(folder, exist_ok=True)
    if manifest is not None:
        with open(os.path.join(folder, "tool.json"), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh)
    for rel, content in (extra or {}).items():
        path = os.path.join(folder, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    with open(os.path.join(folder, "__init__.py"), "w", encoding="utf-8") as fh:
        fh.write(source)
    return folder


def tools_root(home):
    root = os.path.join(str(home), "scrinium", "tools")
    os.makedirs(root, exist_ok=True)
    return root


RELATIVE_TOOL = (
    "from .logic.rules import value\n"
    "NAME = 'Relative'\n"
    "RUNS = []\n"
    "\n"
    "def start():\n"
    "    RUNS.append('start')\n"
    "    return {'text': f'value={value()} runs={len(RUNS)}'}\n"
    "\n"
    "def preview():\n"
    "    return {'files': [{'name': 'a', 'size': 3}]}\n"
    "\n"
    "def run_action(key):\n"
    "    RUNS.append(key)\n"
    "    return {'text': f'{key} runs={len(RUNS)}'}\n"
)


def test_relative_imports_work_without_touching_sys_path(tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "relative", RELATIVE_TOOL,
                 extra={"logic/__init__.py": "",
                        "logic/rules.py": "def value():\n    return 42\n"})
    before = list(sys.path)

    tools = core.find_tools()

    assert [t.id for t in tools] == ["relative"]
    assert tools[0].error == ""
    assert tools[0].start()["text"] == "value=42 runs=1"
    assert sys.path == before
    assert not any(os.path.basename(str(entry)) == "relative"
                   for entry in sys.path)


def test_tool_has_no_path_property():
    assert not hasattr(core.Tool, "path")


def test_two_tools_may_share_a_helper_folder_name(tmp_path, config_home):
    root = tools_root(config_home)
    for ident in ("alpha", "beta"):
        install_tool(root, ident, RELATIVE_TOOL,
                     extra={"logic/__init__.py": "",
                            "logic/rules.py":
                                f"def value():\n    return '{ident}'\n"})
    tools = {t.id: t for t in core.find_tools()}
    assert tools["alpha"].start()["text"] == "value=alpha runs=1"
    assert tools["beta"].start()["text"] == "value=beta runs=1"


def test_module_is_loaded_once_and_keeps_its_state(tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "relative", RELATIVE_TOOL,
                 extra={"logic/__init__.py": "",
                        "logic/rules.py": "def value():\n    return 42\n"})
    before = list(sys.path)

    first = core.find_tools()[0]
    assert first.start()["text"] == "value=42 runs=1"

    second = core.find_tools()[0]
    assert second.module is first.module
    assert second.start()["text"] == "value=42 runs=2"

    bridge.preview("relative")
    bridge.action("relative", "undo")
    assert core.find_tools()[0].start()["text"] == "value=42 runs=4"
    assert sys.path == before


def test_edit_to_the_folder_reloads_the_module(tmp_path, config_home):
    root = tools_root(config_home)
    folder = install_tool(root, "relative", RELATIVE_TOOL,
                          extra={"logic/__init__.py": "",
                                 "logic/rules.py": "def value():\n    return 42\n"})
    first = core.find_tools()[0]
    assert first.start()["text"] == "value=42 runs=1"

    time.sleep(0.05)
    with open(os.path.join(folder, "logic", "rules.py"), "w",
              encoding="utf-8") as fh:
        fh.write("def value():\n    return 99\n")

    second = core.find_tools()[0]
    assert second.module is not first.module
    assert second.start()["text"] == "value=99 runs=1"


def test_reload_tools_clears_the_cache(tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "relative", RELATIVE_TOOL,
                 extra={"logic/__init__.py": "",
                        "logic/rules.py": "def value():\n    return 42\n"})
    first = core.find_tools()[0]
    assert first.start()["text"] == "value=42 runs=1"
    assert os.path.abspath(first.folder) in core._CACHE
    old_module = sys.modules["scrinium_tool_relative"]
    old_rules = sys.modules["scrinium_tool_relative.logic.rules"]

    tools = core.reload_tools()

    assert tools[0].module is not first.module
    assert tools[0].start()["text"] == "value=42 runs=1"
    assert sys.modules["scrinium_tool_relative"] is not old_module
    assert sys.modules["scrinium_tool_relative.logic.rules"] is not old_rules


def test_a_crash_is_not_stored_on_the_tool(tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "crash", "NAME = 'Crash'\nCOUNT = []\n"
                 "def start():\n    COUNT.append(1)\n"
                 "    if len(COUNT) == 1:\n        raise RuntimeError('boom')\n"
                 "    return {'text': 'ok'}\n")
    tool = core.find_tools()[0]
    result = tool.start()
    assert result["error"] is True
    assert "boom" in result["text"]
    assert tool.error == ""

    again = core.find_tools()[0]
    assert again.error == ""
    assert again.check() == (True, "")
    assert again.start()["text"] == "ok"


def test_broken_tool_stays_broken_until_it_is_reloaded(tmp_path, config_home):
    root = tools_root(config_home)
    folder = install_tool(root, "broken", "this is not python(((\n")
    first = core.find_tools()[0]
    assert first.error
    assert first.module is None

    time.sleep(0.05)
    with open(os.path.join(folder, "__init__.py"), "w", encoding="utf-8") as fh:
        fh.write("NAME = 'Fixed'\n"
                 "def start(): return {'text': 'now ok'}\n")

    second = core.find_tools()[0]
    err = second.error
    assert not err, err
    assert second.start()["text"] == "now ok"


def test_disabled_tool_is_listed_from_tool_json_without_import(
        tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "off", "raise SystemExit('must not be imported')\n",
                 manifest={"id": "off", "name": "Switched Off",
                           "version": "1.0.0", "beta": True})
    cfg = settings.Settings.load()
    cfg.toggle_tool("off", False)
    cfg.save()
    assert "scrinium_tool_off" not in sys.modules

    tools = core.find_tools()

    assert [t.id for t in tools] == ["off"]
    assert tools[0].name == "Switched Off"
    assert tools[0].beta is True
    assert tools[0].module is None
    assert tools[0].error == ""
    assert core.enabled(tools[0]) is False
    assert "scrinium_tool_off" not in sys.modules
    assert os.path.abspath(tools[0].folder) not in core._CACHE


def test_disabled_tool_name_falls_back_to_the_folder(tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "off", "raise SystemExit('must not be imported')\n")
    cfg = settings.Settings.load()
    cfg.toggle_tool("off", False)
    cfg.save()

    row = core.find_tools()[0]

    assert row.id == "off"
    assert row.name == "off"


def test_disabled_tool_is_blocked_from_preview_and_run_action(
        tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "relative", RELATIVE_TOOL,
                 manifest={"id": "relative", "name": "Relative",
                           "version": "1.0.0"},
                 extra={"logic/__init__.py": "",
                        "logic/rules.py": "def value():\n    return 42\n"})
    cfg = settings.Settings.load()
    cfg.toggle_tool("relative", False)
    cfg.save()

    preview = bridge.preview("relative")
    assert preview["files"] == []
    assert "switched off" in preview["error"]

    action = bridge.action("relative", "undo")
    assert action["error"] is True
    assert "switched off" in action["text"]

    started = bridge.start_tool("relative")
    assert started["error"] is True
    assert "switched off" in started["text"]

    tree = bridge.tool_ui("relative")
    assert tree["ok"] is False
    assert tree["ui"] is None
    assert "switched off" in tree["error"]

    event = bridge.tool_ui_event("relative", "undo", {})
    assert event["ok"] is False
    assert "switched off" in event["error"]
    assert "scrinium_tool_relative" not in sys.modules


def test_switching_a_tool_off_drops_its_loaded_module(tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "relative", RELATIVE_TOOL,
                 manifest={"id": "relative", "name": "Relative",
                           "version": "1.0.0"},
                 extra={"logic/__init__.py": "",
                        "logic/rules.py": "def value():\n    return 42\n"})
    assert core.find_tools()[0].start()["text"] == "value=42 runs=1"
    assert "scrinium_tool_relative" in sys.modules

    cfg = settings.Settings.load()
    cfg.toggle_tool("relative", False)
    cfg.save()
    tool = core.find_tools()[0]

    assert tool.module is None
    assert "scrinium_tool_relative" not in sys.modules
    assert "scrinium_tool_relative.logic.rules" not in sys.modules

    cfg = settings.Settings.load()
    cfg.toggle_tool("relative", True)
    cfg.save()
    back = core.find_tools()[0]
    assert back.start()["text"] == "value=42 runs=1"


def test_enabled_tool_still_previews_and_runs_actions(tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "relative", RELATIVE_TOOL,
                 manifest={"id": "relative", "name": "Relative",
                           "version": "1.0.0"},
                 extra={"logic/__init__.py": "",
                        "logic/rules.py": "def value():\n    return 42\n"})

    assert bridge.preview("relative")["files"][0]["name"] == "a"
    assert bridge.action("relative", "undo")["text"] == "undo runs=1"
    assert bridge.start_tool("relative")["text"] == "value=42 runs=2"


def test_state_lists_a_disabled_tool_as_off_and_loadable(
        tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "off", "raise SystemExit('must not be imported')\n",
                 manifest={"id": "off", "name": "Off", "version": "1.0.0"})
    cfg = settings.Settings.load()
    cfg.toggle_tool("off", False)
    cfg.save()

    state = bridge.state()
    row = state["tools"][0]

    assert row["id"] == "off"
    assert row["name"] == "Off"
    assert row["on"] is False
    assert row["ready"] is True


def test_runner_treats_a_disabled_tool_without_module_as_disabled(
        tmp_path, config_home):
    from scrinium import runner

    cfg = settings.Settings.load()
    cfg.toggle_tool("off", False)
    cfg.save()
    tool = types.SimpleNamespace(module=None, id="off", error="")
    assert runner.supports(tool, "start") is False
    result = runner.call(tool, "start", [])
    assert result["ok"] is False
    assert result["error"] == "disabled"
    broken = types.SimpleNamespace(module=None, id="broken", error="boom")
    assert runner.call(broken, "start", [])["error"].startswith("tool did not load")


SLOW_TOOL = (
    "import threading\n"
    "NAME = 'Slow'\n"
    "ENTERED = threading.Event()\n"
    "RELEASE = threading.Event()\n"
    "RUNS = []\n"
    "\n"
    "def start():\n"
    "    RUNS.append('start')\n"
    "    ENTERED.set()\n"
    "    RELEASE.wait(5)\n"
    "    RELEASE.clear()\n"
    "    return {'text': f'start runs={len(RUNS)}'}\n"
    "\n"
    "def run_action(key):\n"
    "    RUNS.append(key)\n"
    "    ENTERED.set()\n"
    "    RELEASE.wait(5)\n"
    "    RELEASE.clear()\n"
    "    return {'text': f'{key} runs={len(RUNS)}'}\n"
)


def _slow_tool(root) -> None:
    install_tool(root, "slow", SLOW_TOOL,
                 manifest={"id": "slow", "name": "Slow", "version": "1.0.0"})


def _tool_module(ident: str):
    return sys.modules[f"scrinium_tool_{ident}"]


def _while_busy(monkeypatch, call, busy_calls):
    """Runs `call` in a thread that blocks inside the tool until released."""
    results = {}
    tools = {t.id: t for t in core.find_tools()}

    def run():
        try:
            results["first"] = call()
        except Exception as exc:  # pragma: no cover - surfaced below
            results["error"] = exc

    # The scan is not thread safe: a second find_tools() would drop the loaded
    # module and with it the events the worker is blocked on.
    monkeypatch.setattr(bridge.core, "find_tools", lambda *a, **k: list(tools.values()))
    worker = threading.Thread(target=run)
    worker.start()
    module = next(entry[1] for entry in core._CACHE.values())
    assert module.ENTERED.wait(5), "the tool never started"
    busy_calls()
    module.RELEASE.set()
    worker.join(5)
    assert not worker.is_alive()
    return results["first"]


def test_a_concurrent_start_returns_busy_while_a_tool_runs(
        tmp_path, config_home, monkeypatch):
    root = tools_root(config_home)
    _slow_tool(root)
    refused = {}

    first = _while_busy(
        monkeypatch,
        lambda: bridge.start_tool("slow"),
        lambda: refused.update(bridge.start_tool("slow")))

    assert first["text"] == "start runs=1"
    assert first["error"] is False
    assert refused["error"] is True
    assert refused["text"] == bridge.texts.say("error.tool_busy")
    assert "not running" not in refused["text"].lower()
    assert _tool_module("slow").RUNS == ["start"]


def test_a_concurrent_action_returns_busy_while_a_tool_runs(
        tmp_path, config_home, monkeypatch):
    root = tools_root(config_home)
    _slow_tool(root)
    refused = {}

    first = _while_busy(
        monkeypatch,
        lambda: bridge.action("slow", "undo"),
        lambda: refused.update(bridge.action("slow", "undo")))

    assert first["text"] == "undo runs=1"
    assert refused["error"] is True
    assert refused["text"] == bridge.texts.say("error.tool_busy")
    assert _tool_module("slow").RUNS == ["undo"]


def test_a_start_during_a_start_is_refused_and_the_next_start_runs(
        tmp_path, config_home, monkeypatch):
    """A busy start neither queues nor runs twice; the lock frees afterwards."""
    root = tools_root(config_home)
    _slow_tool(root)
    refused = {}

    first = _while_busy(
        monkeypatch,
        lambda: bridge.start_tool("slow"),
        lambda: refused.update(bridge.start_tool("slow")))

    assert first["text"] == "start runs=1"
    assert refused["text"] == bridge.texts.say("error.tool_busy")
    assert bridge.start_tool("slow")["text"] == "start runs=2"


def test_the_busy_lock_is_released_after_a_crashing_tool(
        tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "crash", "NAME = 'Crash'\n"
                 "def start():\n    raise RuntimeError('boom')\n")
    first = bridge.start_tool("crash")
    assert first["error"] is True and "boom" in first["text"]
    again = bridge.start_tool("crash")
    assert again["text"] == first["text"]
    assert again["error"] is True


SETTINGS_TOOL = (
    "NAME = 'Settings'\n"
    "SETTINGS = {\n"
    "    'label': (str, 'default', 'name'),\n"
    "    'limit': (int, 3, 'count'),\n"
    "    'enabled': (bool, True, 'switch'),\n"
    "}\n"
    "\n"
    "def start(label='default', limit=3, enabled=True):\n"
    "    return {'text': f'{label} {limit} {enabled}'}\n"
)


def test_the_window_start_uses_the_saved_tool_settings(tmp_path, config_home):
    from scrinium import runner

    root = tools_root(config_home)
    install_tool(root, "settings", SETTINGS_TOOL,
                 manifest={"id": "settings", "name": "Settings",
                           "version": "1.0.0"})
    tool = runner.load("settings")
    assert runner.write_settings(tool, "settings",
                                 {"label": "from-file", "limit": 7})["ok"]

    started = bridge.start_tool("settings")
    assert started["error"] is False
    assert started["text"] == "from-file 7 True"
    called = runner.call(tool, "start", [],
                         {"label": "from-file", "limit": 7, "enabled": True})
    assert called["result"]["text"] == started["text"]


def test_the_window_start_leaves_out_settings_the_tool_does_not_take(
        tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "plain_start", "NAME = 'Plain'\n"
                 "SETTINGS = {'label': (str, 'default', 'name')}\n"
                 "def start():\n"
                 "    return {'text': 'plain'}\n",
                 manifest={"id": "plain_start", "name": "Plain",
                           "version": "1.0.0"})

    started = bridge.start_tool("plain_start")
    assert started["error"] is False
    assert started["text"] == "plain"


def test_the_window_start_does_not_pass_settings_the_signature_lacks(
        tmp_path, config_home):
    root = tools_root(config_home)
    install_tool(root, "one_keyword", "NAME = 'One'\n"
                 "SETTINGS = {'label': (str, 'default', 'name'),\n"
                 "            'limit': (int, 3, 'count')}\n"
                 "def start(label='default'):\n"
                 "    return {'text': label}\n",
                 manifest={"id": "one_keyword", "name": "One",
                           "version": "1.0.0"})

    started = bridge.start_tool("one_keyword")
    assert started["error"] is True
    assert "limit" in started["text"]


def test_the_window_action_uses_the_saved_tool_settings(tmp_path, config_home):
    from scrinium import runner

    root = tools_root(config_home)
    install_tool(root, "acting", "NAME = 'Act'\n"
                 "SETTINGS = {'label': (str, 'default', 'name')}\n"
                 "def start():\n"
                 "    return {'text': 'start', 'actions': [('Undo', 'u1')]}\n"
                 "def run_action(key, label='default'):\n"
                 "    return {'text': f'{key} {label}'}\n",
                 manifest={"id": "acting", "name": "Act", "version": "1.0.0"})
    tool = runner.load("acting")
    assert runner.write_settings(tool, "acting", {"label": "saved"})["ok"]

    assert bridge.action("acting", "u1")["text"] == "u1 saved"
    assert bridge.action("acting", "u1")["error"] is False


def test_the_window_start_keeps_a_default_when_the_file_holds_a_bad_value(
        tmp_path, config_home):
    from scrinium import runner

    root = tools_root(config_home)
    install_tool(root, "settings_bad", SETTINGS_TOOL,
                 manifest={"id": "settings_bad", "name": "Settings",
                           "version": "1.0.0"})
    folder = os.path.dirname(runner.settings_path("settings_bad"))
    os.makedirs(folder, exist_ok=True)
    with open(runner.settings_path("settings_bad"), "w",
              encoding="utf-8") as fh:
        json.dump({"limit": "lots", "label": "kept"}, fh)

    started = bridge.start_tool("settings_bad")
    assert started["error"] is False
    assert started["text"] == "kept 3 True"


def test_preview_counts_and_errors_reach_the_window(tmp_path, config_home):
    """The window shows moved/skipped/checked and a real error, not "No items"."""
    root = tools_root(config_home)
    install_tool(root, "many", "NAME = 'Many'\n"
                 "def preview():\n"
                 "    return {'files': [{'name': 'f%03d' % i, 'target': 'Docs'}\n"
                 "                       for i in range(250)],\n"
                 "            'checked': 250, 'moved': 240, 'skipped': 10}\n")
    install_tool(root, "broken", "NAME = 'Broken'\n"
                 "def preview():\n"
                 "    raise RuntimeError('cannot scan the folder')\n")
    install_tool(root, "junk", "NAME = 'Junk'\n"
                 "def preview():\n"
                 "    return {'files': 'not a list', 'checked': 'many',"
                 "            'moved': None, 'skipped': -3}\n")

    many = bridge.preview("many")
    assert len(many["files"]) == 200
    assert many["checked"] == 250
    assert many["moved"] == 240
    assert many["skipped"] == 10
    assert "error" not in many

    broken = bridge.preview("broken")
    assert broken["files"] == []
    assert "cannot scan the folder" in broken["error"]
    assert broken["checked"] == 0
    assert broken["moved"] == 0 and broken["skipped"] == 0

    junk = bridge.preview("junk")
    assert junk["files"] == []
    assert junk["checked"] == 0
    assert junk["moved"] == 0 and junk["skipped"] == 0
    assert "error" not in junk

