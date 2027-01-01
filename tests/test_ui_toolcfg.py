"""Settings and rules as .toolcfg: export, import and the refusal rules."""

from __future__ import annotations

import json

from scrinium import bridge, settings as settings_mod, toolcfg


# -- .toolcfg export / import -----------------------------------------------

def _home(monkeypatch, tmp_path):
    home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    return home


def test_export_writes_settings_and_rules_as_json(monkeypatch, tmp_path):
    _home(monkeypatch, tmp_path)
    cfg = settings_mod.Settings.load()
    cfg.language = "de"
    cfg.theme = "dark"
    cfg.console_on_start = "on"
    cfg.console_width = 380
    cfg.simple_view = True
    cfg.save()
    target = tmp_path / "backup.toolcfg"
    out = bridge.export_toolcfg(str(target))
    assert out["ok"] is True
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["kind"] == toolcfg.TOOLCFG_KIND
    assert data["settings"]["language"] == "de"
    assert data["settings"]["theme"] == "dark"
    assert data["settings"]["console_on_start"] == "on"
    assert data["settings"]["console_width"] == 380
    assert data["settings"]["simple_view"] is True


def test_export_adds_the_toolcfg_suffix_when_missing(monkeypatch, tmp_path):
    _home(monkeypatch, tmp_path)
    out = bridge.export_toolcfg(str(tmp_path / "settings"))
    assert out["ok"] is True
    assert out["path"].endswith("settings.toolcfg")


def test_import_merges_settings_and_keeps_unlisted_keys(monkeypatch, tmp_path):
    _home(monkeypatch, tmp_path)
    cfg = settings_mod.Settings.load()
    cfg.theme = "light"
    cfg.console_width = 300
    cfg.save()
    source = tmp_path / "in.toolcfg"
    source.write_text(json.dumps({
        "kind": toolcfg.TOOLCFG_KIND,
        "settings": {"language": "de", "theme": "dark", "console_width": 480,
                     "bogus": 1},
    }), encoding="utf-8")
    out = bridge.import_toolcfg(str(source))
    assert out["ok"] is True
    assert sorted(out["applied"]) == ["console_width", "language", "theme"]
    again = settings_mod.Settings.load()
    assert again.language == "de"
    assert again.console_on_start == "last"
    assert again.console_width == 480


def test_import_rejects_a_foreign_or_broken_file(monkeypatch, tmp_path):
    _home(monkeypatch, tmp_path)
    missing = bridge.import_toolcfg(str(tmp_path / "nope.toolcfg"))
    assert missing["ok"] is False and missing["message"] == "not_found"
    broken = tmp_path / "broken.toolcfg"
    broken.write_text("{not json", encoding="utf-8")
    assert bridge.import_toolcfg(str(broken))["message"] == "unreadable"
    other = tmp_path / "other.toolcfg"
    other.write_text(json.dumps({"kind": "other.app"}), encoding="utf-8")
    assert bridge.import_toolcfg(str(other))["message"] == "wrong_kind"


def test_import_never_writes_a_tool_file_outside_the_config(monkeypatch, tmp_path):
    home = _home(monkeypatch, tmp_path)
    source = tmp_path / "evil.toolcfg"
    source.write_text(json.dumps({
        "kind": toolcfg.TOOLCFG_KIND,
        "settings": {"theme": "dark"},
        "tools": {"../escape": {"limit": 5}, "demo": {"limit": 7}},
    }), encoding="utf-8")
    out = bridge.import_toolcfg(str(source))
    assert out["ok"] is True
    assert out["tools"] == 1
    saved = home / "scrinium" / "tools" / "demo.json"
    assert json.loads(saved.read_text(encoding="utf-8")) == {"limit": 7}
    assert not (home / "scrinium" / "escape.json").exists()
