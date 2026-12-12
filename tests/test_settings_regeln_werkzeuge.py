"""Own tools and sorting rules in the settings.

Regression covered here: `tool_add` once searched for the text ``def start``
and thereby rejected the bundled sorter, whose entry point is called
``starte``. Both `start` and `starte` are valid, anything without a start
function is not.
"""

from __future__ import annotations

import json

import pytest

from scrinium.settings import Settings


# --------------------------------------------------------------------------
# own rules
# --------------------------------------------------------------------------
def test_rule_gets_dot():
    cfg = Settings.default()
    rule = cfg.rule_add("ext", "xyz", "Dokumente")
    assert rule == {"kind": "ext", "value": ".xyz", "target": "Dokumente"}


def test_rule_ignores_case():
    cfg = Settings.default()
    rule = cfg.rule_add("EXT", ".ABC", "Bilder")
    assert rule["value"] == ".abc"
    assert rule["kind"] == "ext"


def test_pattern_gets_no_dot():
    cfg = Settings.default()
    rule = cfg.rule_add("pattern", "rechnung*", "Dokumente")
    assert rule["value"] == "rechnung*"
    assert rule["kind"] == "pattern"


@pytest.mark.parametrize("kind,value,target", [
    ("unsinn", "q", "Z"),
    ("ext", "", "Z"),
    ("pattern", "", "Z"),
    ("ext", "q", ""),
])
def test_invalid_rules_rejected(kind, value, target):
    cfg = Settings.default()
    assert cfg.rule_add(kind, value, target) is None
    assert cfg.rules == []


def test_duplicate_rule_once():
    cfg = Settings.default()
    cfg.rule_add("ext", "dup", "Z")
    cfg.rule_add("ext", ".dup", "Z")
    assert len(cfg.rules) == 1


def test_rule_remove():
    cfg = Settings.default()
    cfg.rule_add("ext", "xyz", "Dokumente")
    assert cfg.rule_remove("ext", ".xyz") is True
    assert cfg.rules == []
    assert cfg.rule_remove("ext", ".xyz") is False


def test_rules_survive_reload(tmp_path, monkeypatch):
    """Regression: Settings.load() silently discarded list fields."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    cfg = Settings.default()
    cfg.rule_add("ext", "qqq", "Dokumente")
    cfg.rule_add("pattern", "rechnung*", "Bilder")
    cfg.save()

    fresh = Settings.load()
    assert len(fresh.rules) == 2
    values = {r["value"] for r in fresh.rules}
    assert values == {".qqq", "rechnung*"}


def test_tool_list_survives_reload(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    cfg = Settings.default()
    cfg.own_tools.append({"path": "C:/x/mein", "name": "mein",
                          "source": "user"})
    cfg.save()
    assert len(Settings.load().own_tools) == 1


def test_broken_types_ignored(tmp_path, monkeypatch):
    """The file must not turn into a broken structure."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    cfg = Settings.default()
    path = cfg.save()

    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"language": 42,                 # int instead of str
                   "downloads_min_age": "viel",    # text instead of int
                   "rules": "keine liste",         # str instead of list
                   "own_tools": {"a": 1},          # dict instead of list
                   "tools_enabled": ["x"]}, fh)    # list instead of dict
    # load() must discard it instead of crashing
    fresh = Settings.load()
    assert fresh.language == "de"               # default kept
    assert fresh.downloads_min_age == 30
    assert fresh.rules == []
    assert isinstance(fresh.own_tools, list)
    assert fresh.tools_enabled == {}            # list discarded


# --------------------------------------------------------------------------
# own tools
# --------------------------------------------------------------------------
def _tool(folder, content):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "__init__.py").write_text(content, encoding="utf-8")
    return str(folder)


@pytest.mark.parametrize("start_fn", [
    'NAME = "A"\ndef starte():\n    pass\n',
    'NAME = "B"\ndef start():\n    pass\n',
    'NAME = "C"\n\ndef starte():\n    return {}\n',
])
def test_start_and_starte_valid(tmp_path, start_fn):
    """Regression: only "def start" was searched for.

    The bundled sorter names its function `starte`. After the bug every
    real tool was rejected as "KEIN WERKZEUG".
    """
    folder = _tool(tmp_path / "w" / "mein", start_fn)
    cfg = Settings.default()
    assert cfg.tool_add(folder) == "OK"
    assert len(cfg.own_tools) == 1


@pytest.mark.parametrize("content", [
    "",                                              # empty file
    'X = 1\ndef hilfe():\n    pass\n',          # no start function
    'def starte():\n    pass\n',                     # no NAME
    "nur Text, kein Code",                          # free text
])
def test_no_tool_rejected(tmp_path, content):
    folder = _tool(tmp_path / "w" / "quatsch", content)
    cfg = Settings.default()
    assert cfg.tool_add(folder) == "KEIN WERKZEUG"
    assert cfg.own_tools == []


def test_missing_folder(tmp_path):
    cfg = Settings.default()
    assert cfg.tool_add(str(tmp_path / "gibtsnicht")) == "ORDNER FEHLT"
    assert cfg.tool_add("") == "ORDNER FEHLT"


def test_folder_without_init(tmp_path):
    folder = tmp_path / "leer"
    folder.mkdir()
    cfg = Settings.default()
    assert cfg.tool_add(str(folder)) == "KEIN WERKZEUG"


def test_same_tool_once(tmp_path):
    folder = _tool(tmp_path / "w" / "mein", 'NAME = "A"\ndef starte():\n    pass\n')
    cfg = Settings.default()
    assert cfg.tool_add(folder) == "OK"
    assert cfg.tool_add(folder) == "SCHON DABEI"
    assert len(cfg.own_tools) == 1


def test_tool_remove(tmp_path):
    folder = _tool(tmp_path / "w" / "mein", 'NAME = "A"\ndef starte():\n    pass\n')
    cfg = Settings.default()
    cfg.tool_add(folder)
    assert cfg.tool_remove(folder) is True
    assert cfg.own_tools == []
    assert cfg.tool_remove(folder) is False


def test_target_folder_never_translated(tmp_path, monkeypatch):
    """The physical folder names stay German, always."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    cfg = Settings.default()
    cfg.rule_add("ext", "xyz", "Präsentationen")
    cfg.save()
    fresh = Settings.load()
    assert fresh.rules[0]["target"] == "Präsentationen"


def test_tool_switch_survives_reload(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    cfg = Settings.default()
    cfg.toggle_tool("downloadsorter", False)
    cfg.save()
    assert Settings.load().tool_is_enabled("downloadsorter") is False

    # on by default
    assert Settings.default().tool_is_enabled("neuwerkzeug") is True
