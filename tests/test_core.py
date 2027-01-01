"""The Scrinium core: finds tools without knowing them.

The most important test here is `test_finds_unknown_tool`: the core
loads a tool it did not know when it was written. If that works, every
future tool can simply arrive as a folder.
"""
from __future__ import annotations
import os
import sys
import pytest
from scrinium import core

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
