"""The .tool package format: manifest checks, path safety, installation."""

from __future__ import annotations

import json
import os
import zipfile

import pytest

from scrinium import package

MANIFEST = {"id": "beispiel", "name": "Beispiel", "version": "1.0.0"}

TOOL = '''
NAME = "Beispiel"
BETA = False

def start(state):
    return {"text": "hallo", "actions": [], "data": {}}

def preview(wid, state):
    return {"text": "vorschau", "actions": [], "data": {}}
'''


def build(tmp_path, entries, name="package.tol"):
    path = tmp_path / name
    with zipfile.ZipFile(path, "w") as zf:
        for file, content in entries.items():
            zf.writestr(file, content)
    return str(path)


def valid(tmp_path, root="", manifest=None):
    entries = {
        f"{root}tool.json": json.dumps(manifest or MANIFEST),
        f"{root}__init__.py": TOOL,
    }
    return build(tmp_path, entries, name="gueltig.tol")


def test_valid_package_passes(tmp_path):
    ok, message, manifest = package.check(valid(tmp_path))
    assert ok is True
    assert message == "ok"
    assert manifest["id"] == "beispiel"


def test_single_top_folder_is_allowed(tmp_path):
    ok, _, manifest = package.check(valid(tmp_path, root="beispiel/"))
    assert ok is True
    assert manifest["id"] == "beispiel"


def test_install_unpacks_next_to_others(tmp_path):
    target = tmp_path / "tools"
    result = package.install(valid(tmp_path), str(target))

    assert result["ok"] is True
    assert result["id"] == "beispiel"
    assert os.path.isfile(os.path.join(result["path"], "__init__.py"))
    assert os.path.isfile(os.path.join(result["path"], "tool.json"))


def test_install_twice_replaces_the_files(tmp_path):
    target = tmp_path / "tools"
    source = valid(tmp_path)
    first = package.install(source, str(target))
    assert first["ok"] is True

    second = package.install(source, str(target))
    assert second["ok"] is True
    assert second["path"] == first["path"]
    assert os.path.isfile(os.path.join(second["path"], "__init__.py"))


def test_path_traversal_is_refused(tmp_path):
    path = build(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": TOOL,
        "../../boese.py": "print('nein')",
    })
    ok, message, _ = package.check(path)
    assert ok is False
    assert message == "unsafe_path"


def test_foreign_file_types_are_refused(tmp_path):
    path = build(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": TOOL,
        "helfer.exe": "MZ",
    })
    ok, message, _ = package.check(path)
    assert ok is False
    assert message == "file_not_allowed"


def test_manifest_is_required(tmp_path):
    path = build(tmp_path, {"__init__.py": TOOL})
    ok, message, _ = package.check(path)
    assert ok is False
    assert message == "no_manifest"


def test_entry_file_is_required(tmp_path):
    path = build(tmp_path, {"tool.json": json.dumps(MANIFEST)})
    ok, message, _ = package.check(path)
    assert ok is False
    assert message == "no_tool"


@pytest.mark.parametrize("field", ["id", "name", "version"])
def test_manifest_fields_are_required(tmp_path, field):
    manifest = dict(MANIFEST)
    manifest[field] = ""
    path = valid(tmp_path, manifest=manifest)
    ok, message, details = package.check(path)
    assert ok is False
    assert message == "incomplete_manifest"
    assert details["field"] == field


def test_id_must_be_plain(tmp_path):
    path = valid(tmp_path, manifest={"id": "../boese", "name": "X", "version": "1"})
    ok, message, details = package.check(path)
    assert ok is False
    assert message == "incomplete_manifest"
    assert details["field"] == "id"


def test_plain_file_is_no_package(tmp_path):
    path = tmp_path / "none.tol"
    path.write_text("nur text")
    ok, message, _ = package.check(str(path))
    assert ok is False
    assert message == "not_a_package"


def test_missing_file_is_reported(tmp_path):
    ok, message, _ = package.check(str(tmp_path / "missing.tol"))
    assert ok is False
    assert message == "missing_file"


def test_pack_roundtrip(tmp_path):
    source = tmp_path / "quellwerkzeug"
    source.mkdir()
    (source / "__init__.py").write_text(TOOL)
    (source / "notiz.md").write_text("doku")
    (source / "bild.exe").write_text("MZ")

    package_file = package.pack(str(source), str(tmp_path / "quellwerkzeug.tol"))
    ok, message, manifest = package.check(package_file)
    assert ok is True, message
    assert manifest["id"] == "quellwerkzeug"

    with zipfile.ZipFile(package_file) as zf:
        names = zf.namelist()
    assert "quellwerkzeug/tool.json" in names
    assert "quellwerkzeug/__init__.py" in names
    assert not any(n.endswith(".exe") for n in names)


def test_tool_is_the_canonical_suffix():
    assert package.EXTENSIONS[0] == ".tool"
    assert ".tol" in package.EXTENSIONS


def test_install_accepts_the_tool_suffix(tmp_path):
    target = tmp_path / "tools"
    source = build(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": TOOL,
    }, name="beispiel.tool")

    result = package.install(source, str(target))
    assert result["ok"] is True, result["message"]
    assert result["id"] == "beispiel"


PLAIN_TOOL = '''
def start():
    return {"text": "hallo", "actions": [], "data": {}}
'''

INDIRECT_TOOL = '''
def run_me():
    return {"text": "hallo", "actions": [], "data": {}}

start = run_me
'''


def test_package_without_name_is_installed(tmp_path, monkeypatch):
    """The manifest carries the name; __init__.py does not need NAME."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    from scrinium import settings as settings_mod

    source = build(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": PLAIN_TOOL,
    }, name="no_name.tool")
    result = package.install(source, settings_mod.tools_dir())
    assert result["ok"] is True, result["message"]
    assert result["id"] == "beispiel"

    message = settings_mod.Settings().tool_add(result["path"])
    assert message == "ok"


def test_start_assigned_to_another_function_is_accepted(tmp_path, monkeypatch):
    """`start = other_function` is a start too (review 2.3)."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    from scrinium import settings as settings_mod

    source = build(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": INDIRECT_TOOL,
    }, name="indirect.tool")
    result = package.install(source, settings_mod.tools_dir())
    assert result["ok"] is True, result["message"]

    message = settings_mod.Settings().tool_add(result["path"])
    assert message == "ok"


def test_failed_registration_removes_the_unpacked_folder(tmp_path, monkeypatch):
    """A package the host refuses leaves nothing behind to be loaded."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    from scrinium import bridge, settings as settings_mod

    broken = build(tmp_path, {
        "tool.json": json.dumps(MANIFEST),
        "__init__.py": "print('no start')\n",
    }, name="broken.tool")
    result = bridge.install_tool_package(broken)
    assert result["ok"] is False
    assert result["message"] == "no_tool"

    folder = os.path.join(settings_mod.tools_dir(), "beispiel")
    assert not os.path.isdir(folder)
    assert settings_mod.Settings.load().own_tools == []

    from scrinium import core
    assert [tool.id for tool in core.find_tools()] == []

