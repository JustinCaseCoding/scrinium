"""What happens to config.json when it is unreadable or partly hand-made."""

from __future__ import annotations

import json
import logging

import pytest

from scrinium import bridge, settings


@pytest.fixture()
def cfg_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def config_file(home):
    return home / "scrinium" / "config.json"


def broken_file(home):
    return home / "scrinium" / "config.json.broken"


def tool_folder(tmp_path, name="my_tool"):
    folder = tmp_path / name
    folder.mkdir()
    (folder / "__init__.py").write_text(
        "def start():\n    return {'text': 'ok'}\n", encoding="utf-8")
    return folder


def test_malformed_config_is_kept_as_broken(cfg_home, caplog):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    path.write_text('{"own_tools": [', encoding="utf-8")

    with caplog.at_level(logging.ERROR, logger=settings.__name__):
        cfg = settings.Settings.load()

    assert cfg.theme == "system"
    assert not path.exists(), "the broken file must leave the read path"
    assert broken_file(cfg_home).read_text(encoding="utf-8") == '{"own_tools": ['
    assert str(broken_file(cfg_home)) in caplog.text


def test_the_save_after_a_broken_config_keeps_the_old_file(cfg_home):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    path.write_text('{"theme": "dark", "own_tools": [{"path": "/x"}]', encoding="utf-8")

    settings.Settings.load().save()

    assert broken_file(cfg_home).read_text(encoding="utf-8") == (
        '{"theme": "dark", "own_tools": [{"path": "/x"}]')
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "language": "en", "theme": "system", "accent": "", "gui": "modern",
        "dry_run": False, "console_on_start": "last", "console_width": 0,
        "console_collapsed": False, "simple_view": False,
        "tools_enabled": {}, "own_tools": []}


def test_a_config_that_is_not_an_object_is_kept_as_broken(cfg_home):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    path.write_text('["theme", "light"]', encoding="utf-8")

    assert settings.Settings.load().theme == "system"
    assert broken_file(cfg_home).exists()
    assert not path.exists()


def test_a_missing_config_is_left_alone(cfg_home):
    assert settings.Settings.load().theme == "system"
    assert not broken_file(cfg_home).exists()


def test_a_good_config_is_read_without_a_broken_copy(cfg_home):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    path.write_text('{"theme": "light", "language": "de"}', encoding="utf-8")

    cfg = settings.Settings.load()

    assert (cfg.theme, cfg.language) == ("light", "de")
    assert path.exists() and not broken_file(cfg_home).exists()


def test_an_unknown_theme_falls_back_to_system(cfg_home):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    path.write_text('{"theme": "neon"}', encoding="utf-8")

    assert settings.Settings.load().theme == "system"
    assert path.exists(), "a known config is not broken, just out of range"


def test_tool_add_tolerates_entries_without_a_path(cfg_home, tmp_path):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"own_tools": [
        {"name": "nameless"}, {"path": None}, "junk"]}), encoding="utf-8")
    folder = tool_folder(tmp_path)

    cfg = settings.Settings.load()
    assert cfg.tool_add(str(folder)) == "ok"
    assert cfg.own_tools[-1]["path"] == str(folder)


def test_tool_remove_tolerates_entries_without_a_path(cfg_home, tmp_path):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    folder = tool_folder(tmp_path, "keep_me")
    path.write_text(json.dumps({"own_tools": [
        {"name": "nameless"}, {"path": None},
        {"path": str(folder), "name": "keep_me"}]}), encoding="utf-8")

    cfg = settings.Settings.load()

    assert cfg.tool_remove(str(folder)) is True
    assert cfg.own_tools == [{"name": "nameless"}, {"path": None}]
    assert cfg.tool_remove(str(folder)) is False


def test_a_malformed_config_survives_the_next_bridge_save(cfg_home):
    path = config_file(cfg_home)
    path.parent.mkdir(parents=True)
    path.write_text('{"own_tools": [{"path": "/opt/tools/one"}]', encoding="utf-8")

    state = bridge.settings_set_theme("light")

    assert state["settings"]["theme"] == "light"
    assert broken_file(cfg_home).read_text(encoding="utf-8") == (
        '{"own_tools": [{"path": "/opt/tools/one"}]')
    assert json.loads(path.read_text(encoding="utf-8"))["theme"] == "light"
