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


def build(tmp_path, entries, name="package.tool"):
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
    return build(tmp_path, entries, name="gueltig.tool")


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
    path = tmp_path / "none.tool"
    path.write_text("nur text")
    ok, message, _ = package.check(str(path))
    assert ok is False
    assert message == "not_a_package"


def test_missing_file_is_reported(tmp_path):
    ok, message, _ = package.check(str(tmp_path / "missing.tool"))
    assert ok is False
    assert message == "missing_file"


def test_pack_roundtrip(tmp_path):
    source = tmp_path / "quellwerkzeug"
    source.mkdir()
    (source / "__init__.py").write_text(TOOL)
    (source / "notiz.md").write_text("doku")
    (source / "bild.exe").write_text("MZ")

    package_file = package.pack(str(source), str(tmp_path / "quellwerkzeug.tool"))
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
    assert ".tol" not in package.EXTENSIONS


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


def versioned(tmp_path, version, root="", manifest=None):
    data = dict(MANIFEST, version=version)
    data.update(manifest or {})
    entries = {
        f"{root}tool.json": json.dumps(data),
        f"{root}__init__.py": TOOL.replace("hallo", version),
    }
    return build(tmp_path, entries, name=f"beispiel-{version}.tool")


def test_failed_swap_rolls_back_the_old_folder(tmp_path, monkeypatch):
    """A half done swap must leave the working tool, not a broken one."""
    target = tmp_path / "tools"
    first = package.install(versioned(tmp_path, "1.0.0"), str(target))
    assert first["ok"] is True
    old = os.path.join(first["path"], "__init__.py")
    before = open(old, encoding="utf-8").read()

    real_replace = os.replace

    def half_replace(source, destination):
        if os.path.basename(os.fspath(source)).startswith(".tool_") and \
                os.path.basename(os.fspath(destination)) == "beispiel":
            raise OSError("file is locked")
        return real_replace(source, destination)

    monkeypatch.setattr(os, "replace", half_replace)

    second = package.install(versioned(tmp_path, "2.0.0"), str(target))
    monkeypatch.setattr(os, "replace", real_replace)

    assert second["ok"] is False
    assert second["message"] == "unreadable"
    assert os.path.isdir(first["path"])
    assert open(old, encoding="utf-8").read() == before
    assert not os.path.isdir(first["path"] + ".old")
    assert sorted(os.listdir(target)) == ["beispiel"]

    again = package.install(versioned(tmp_path, "2.0.0"), str(target))
    assert again["ok"] is True
    assert "2.0.0" in open(old, encoding="utf-8").read()


def test_old_backup_wins_over_stale_copy(tmp_path):
    """A leftover .old from a crashed run is replaced, not merged."""
    target = tmp_path / "tools"
    first = package.install(versioned(tmp_path, "1.0.0"), str(target))
    assert first["ok"] is True
    stale = first["path"] + ".old"
    os.makedirs(stale)

    second = package.install(versioned(tmp_path, "2.0.0"), str(target))
    assert second["ok"] is True
    assert not os.path.isdir(stale)
    assert os.path.isfile(os.path.join(first["path"], "__init__.py"))
    assert os.listdir(target) == ["beispiel"]


def test_local_data_survives_an_update(tmp_path):
    target = tmp_path / "tools"
    manifest = {"data": "beispiel/data"}
    first = package.install(versioned(tmp_path, "1.0.0", manifest=manifest),
                            str(target))
    assert first["ok"] is True
    store = target / "beispiel" / "data"
    store.mkdir()
    (store / "state.json").write_text("{\"seen\": 3}", encoding="utf-8")

    second = package.install(versioned(tmp_path, "2.0.0", manifest=manifest),
                             str(target))
    assert second["ok"] is True
    assert os.path.isfile(str(store / "state.json"))
    assert "2.0.0" in open(
        os.path.join(second["path"], "__init__.py"), encoding="utf-8").read()

    from scrinium import core
    assert [tool.id for tool in core.find_tools(str(target))] == ["beispiel"]


def test_local_data_returns_when_the_swap_fails(tmp_path, monkeypatch):
    target = tmp_path / "tools"
    manifest = {"data": "beispiel/data"}
    first = package.install(versioned(tmp_path, "1.0.0", manifest=manifest),
                            str(target))
    assert first["ok"] is True
    store = target / "beispiel" / "data"
    store.mkdir()
    (store / "state.json").write_text("keep me", encoding="utf-8")

    real_replace = os.replace

    def broken_swap(source, destination):
        if os.path.basename(os.fspath(source)).startswith(".tool_") and \
                os.path.basename(os.fspath(destination)) == "beispiel":
            raise OSError("locked")
        return real_replace(source, destination)

    monkeypatch.setattr(os, "replace", broken_swap)
    second = package.install(versioned(tmp_path, "2.0.0", manifest=manifest),
                             str(target))
    monkeypatch.setattr(os, "replace", real_replace)

    assert second["ok"] is False
    assert (store / "state.json").read_text(encoding="utf-8") == "keep me"
    assert "1.0.0" in open(
        os.path.join(first["path"], "__init__.py"), encoding="utf-8").read()


def test_package_data_folder_does_not_overwrite_local_data(tmp_path):
    target = tmp_path / "tools"
    manifest = {"data": "beispiel/data"}
    first = package.install(versioned(tmp_path, "1.0.0", manifest=manifest),
                            str(target))
    assert first["ok"] is True
    store = target / "beispiel" / "data"
    store.mkdir()
    (store / "state.json").write_text("mine", encoding="utf-8")

    entries = {
        "tool.json": json.dumps(dict(MANIFEST, version="2.0.0", **manifest)),
        "__init__.py": TOOL,
        "data/state.json": "shipped",
        "data/other.csv": "a,b\n",
    }
    second = package.install(build(tmp_path, entries, name="withdata.tool"),
                             str(target))
    assert second["ok"] is True
    assert (store / "state.json").read_text(encoding="utf-8") == "mine"
    assert not (store / "other.csv").exists()


def test_old_folders_are_not_discovered(tmp_path):
    from scrinium import core

    target = tmp_path / "tools"
    first = package.install(versioned(tmp_path, "1.0.0"), str(target))
    assert first["ok"] is True

    backup = target / "beispiel.old"
    os.makedirs(backup)
    (backup / "__init__.py").write_text(TOOL, encoding="utf-8")

    found = core.find_tools(str(target))
    assert [tool.id for tool in found] == ["beispiel"]
    assert found[0].folder == os.path.join(str(target), "beispiel")


def test_swap_removes_the_backup_after_success(tmp_path):
    target = tmp_path / "tools"
    first = package.install(versioned(tmp_path, "1.0.0"), str(target))
    second = package.install(versioned(tmp_path, "2.0.0"), str(target))
    assert first["ok"] is True and second["ok"] is True
    assert not os.path.isdir(first["path"] + ".old")
    assert sorted(os.listdir(target)) == ["beispiel"]
