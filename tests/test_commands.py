import json
import os
import shutil
import types

import pytest

from scrinium import commands, runner, settings
from scrinium.cli import main


@pytest.fixture()
def cfg_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def read_settings(home) -> dict:
    path = home / "scrinium" / "config.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_settings_set_and_show(cfg_home):
    assert main(["settings", "language=de"]) == 0
    assert read_settings(cfg_home)["language"] == "de"


def test_settings_gui_switch_and_default(cfg_home, capsys):
    assert settings.Settings.load().gui == "modern"
    assert main(["settings", "gui", "legacy"]) == 0
    assert read_settings(cfg_home)["gui"] == "legacy"
    assert main(["settings", "gui=modern"]) == 0
    assert read_settings(cfg_home)["gui"] == "modern"
    assert main(["settings", "gui", "neon"]) == 2
    assert read_settings(cfg_home)["gui"] == "modern"


def test_settings_rejects_unknown_field(cfg_home):
    assert main(["settings", "nope=1"]) == 2


def test_bridge_theme_and_accent_roundtrip(cfg_home):
    from scrinium import bridge

    state = bridge.settings_set_theme("light")
    assert state["settings"]["theme"] == "light"
    state = bridge.settings_set_accent("#0B57D0")
    assert state["settings"]["accent"] == "#0b57d0"
    assert read_settings(cfg_home)["theme"] == "light"
    assert read_settings(cfg_home)["accent"] == "#0b57d0"


def test_bridge_rejects_bad_theme_and_accent(cfg_home):
    from scrinium import bridge

    state = bridge.settings_set_theme("neon")
    assert state["settings"]["theme"] == "system"
    state = bridge.settings_set_accent("not-a-color")
    assert state["settings"]["accent"] == ""


def test_bridge_gui_roundtrip_and_window_paths(cfg_home):
    from scrinium import bridge, window

    state = bridge.settings_set_gui("legacy")
    assert state["settings"]["gui"] == "legacy"
    assert read_settings(cfg_home)["gui"] == "legacy"
    assert window._html_path("modern").replace("\\", "/").endswith("modern_ui/window.html")
    assert window._html_path("legacy").replace("\\", "/").endswith("/window.html")
    state = bridge.settings_set_gui("bogus")
    assert state["settings"]["gui"] == "modern"


def test_update_command_installs_the_wheel_on_linux(cfg_home, monkeypatch, capsys):
    from scrinium import updater
    from scrinium.commands import update_cmd

    info = {"available": True, "current": "1.0", "version": "v1.1",
            "error": "", "wheel_url": "https://example.invalid/x.whl"}
    monkeypatch.setattr(updater, "check_for_update", lambda *a, **k: dict(info))
    monkeypatch.setattr(updater, "source_root", lambda: "")
    monkeypatch.setattr(commands.update_cmd.services.os, "name", "posix")
    monkeypatch.setattr(updater, "apply_wheel_update",
                        lambda info, cfg: {"ok": True, "path": "x.whl", "error": ""})
    assert update_cmd.update_main([]) == 0
    assert "installed v1.1" in capsys.readouterr().out


def test_bridge_update_check_and_install(cfg_home, monkeypatch):
    from scrinium import bridge, updater

    info = {"available": True, "current": "1.0", "version": "v1.1", "error": ""}
    monkeypatch.setattr(updater, "check_for_update", lambda *a, **k: dict(info))
    monkeypatch.setattr(updater, "source_root", lambda: "")
    monkeypatch.setattr(bridge.os, "name", "posix")
    check = bridge.update_check()
    assert check["ok"] is True and check["available"] is True
    assert "1.1" in check["message"]
    monkeypatch.setattr(updater, "apply_wheel_update",
                        lambda info, cfg: {"ok": True, "path": "x.whl", "error": ""})
    install = bridge.update_install()
    assert install["ok"] is True and install["status"] == "installed"
    assert install["restart"] is True
    monkeypatch.setattr(updater, "source_root", lambda: "/tmp/repo")
    monkeypatch.setattr(updater, "pull_source", lambda root: (True, "Fast-forward"))
    install = bridge.update_install()
    assert install["ok"] is True and install["status"] == "pulled"
    assert install["restart"] is True
    monkeypatch.setattr(updater, "source_root", lambda: "")
    monkeypatch.setattr(bridge.os, "name", "nt")
    monkeypatch.setattr(updater, "apply_update",
                        lambda info, cfg: {"ok": True, "path": "scrinium.exe"})
    install = bridge.update_install()
    assert install["ok"] is True and install["status"] == "installed"
    assert install["restart"] is True
    monkeypatch.setattr(bridge.os, "name", "posix")
    monkeypatch.setattr(updater, "apply_wheel_update",
                        lambda info, cfg: {"ok": False, "path": "", "error": "pip failed"})
    install = bridge.update_install()
    assert install["ok"] is False and install["status"] == "install_failed"
    assert install["restart"] is False


def test_settings_show(cfg_home, capsys):
    assert main(["settings"]) == 0
    assert "language" in capsys.readouterr().out


def test_path_prints_config_file(cfg_home, capsys):
    assert main(["path"]) == 0
    assert capsys.readouterr().out.strip().endswith("config.json")


def test_settings_read_includes_gui_and_version(cfg_home):
    from scrinium import VERSION, bridge

    data = bridge.settings_read()
    assert data["gui"] == "modern"
    assert data["version"] == VERSION


def make_package(tmp_path):
    from scrinium import package

    src = tmp_path / "demo"
    src.mkdir()
    (src / "tool.json").write_text(json.dumps({
        "id": "demo",
        "name": "Demo",
        "version": "1.0.0",
        "author": "tester",
    }), encoding="utf-8")
    (src / "__init__.py").write_text(
        "NAME = 'Demo'\n\n\ndef start():\n    return {'ok': True, 'text': 'fine'}\n"
        "\n\ndef check():\n    return True, 'fine'\n",
        encoding="utf-8")
    out = tmp_path / "demo.tool"
    package.pack(str(src), str(out), "1.0.0")
    return out


def test_tools_install_list_disable_remove(cfg_home, tmp_path):
    pkg = make_package(tmp_path)
    assert main(["tools", "install", str(pkg)]) == 0
    assert main(["tools", "disable", "demo"]) == 0
    assert settings.Settings.load().tool_is_enabled("demo") is False
    assert main(["tools", "enable", "demo"]) == 0
    assert settings.Settings.load().tool_is_enabled("demo") is True
    assert main(["tools", "remove", "demo"]) == 0
    assert settings.Settings.load().own_tools == []


def test_tools_pack_uses_manifest_version(cfg_home, tmp_path):
    src = tmp_path / "packme"
    src.mkdir()
    (src / "tool.json").write_text(json.dumps({
        "id": "packme", "name": "Pack me", "version": "3.1.4"}), encoding="utf-8")
    (src / "__init__.py").write_text(
        "NAME = 'Pack me'\n\n\ndef start():\n    return True\n",
        encoding="utf-8")
    out = tmp_path / "packme.tool"
    assert main(["tools", "pack", str(src), "--out", str(out)]) == 0
    from scrinium import package
    ok, message, manifest = package.check(str(out))
    assert ok is True
    assert manifest["version"] == "3.1.4"


def test_tools_pack_json_outputs_manifest(cfg_home, tmp_path, capsys):
    src = tmp_path / "packjson"
    src.mkdir()
    (src / "tool.json").write_text(json.dumps({
        "id": "packjson", "name": "Pack json", "version": "1.2.3"}), encoding="utf-8")
    (src / "__init__.py").write_text(
        "NAME = 'Pack json'\n\n\ndef start():\n    return True\n",
        encoding="utf-8")
    out = tmp_path / "packjson.tool"
    assert main(["tools", "pack", str(src), "--out", str(out), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["path"] == str(out)
    assert payload["manifest"]["id"] == "packjson"
    assert out.is_file()


def test_tools_pack_missing_folder(cfg_home, tmp_path):
    assert main(["tools", "pack", str(tmp_path / "nope")]) == 2


def test_tool_may_use_relative_imports(tmp_path, cfg_home):
    from scrinium import core, runner

    folder = tmp_path / "rel"
    folder.mkdir()
    (folder / "tool.json").write_text(json.dumps({
        "id": "rel", "name": "Rel", "version": "1.0.0"}), encoding="utf-8")
    (folder / "texts.py").write_text(
        "TEXTS = {'en': {'done': '{count} files'}}\n"
        "\n\n"
        "def say(key, **tok):\n"
        "    return TEXTS['en'][key].format(**tok)\n", encoding="utf-8")
    (folder / "__init__.py").write_text(
        "from .texts import say\n"
        "\n"
        "NAME = 'Rel'\n"
        "\n\n"
        "def start():\n"
        "    return {'text': say('done', count=2)}\n", encoding="utf-8")

    tools = core.find_tools(str(tmp_path))
    assert tools and tools[0].error == ""
    result = runner.call(tools[0], "start", [])
    assert result["ok"] is True
    assert runner.describe(result) == "2 files"


def test_tools_install_missing_file(cfg_home, tmp_path):
    assert main(["tools", "install", str(tmp_path / "nope.tool")]) == 2


def test_remove_tool_deletes_an_unregistered_package(cfg_home):
    from scrinium import bridge

    folder = cfg_home / "scrinium" / "tools" / "_manual"
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text(
        "NAME = 'Manual'\n\n\ndef start():\n    return {'text': 'ok'}\n",
        encoding="utf-8")

    state = bridge.state()
    row = next(tool for tool in state["tools"] if tool["id"] == "manual")
    assert row["own"] is True
    assert bridge.remove_tool("manual")["ok"] is True
    assert not folder.exists()


def test_settings_remove_deletes_installed_package(cfg_home):
    from scrinium import bridge

    folder = cfg_home / "scrinium" / "tools" / "_manual"
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text(
        "NAME = 'Manual'\n\n\ndef start():\n    return {'text': 'ok'}\n",
        encoding="utf-8")

    assert bridge.settings_tool_remove(str(folder))["ok"] is True
    assert not folder.exists()


def test_tools_unknown_id(cfg_home):
    assert main(["tools", "remove", "ghost"]) == 2


def test_catalog_list_marks_installed(cfg_home, monkeypatch, capsys):
    rows = [{"id": "demo", "name": "Demo", "version": "1.0.0",
             "repo": "u/r", "asset": "demo.tool"}]
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda url=None: (True, "ok", rows))
    assert main(["catalog"]) == 0
    assert "demo" in capsys.readouterr().out


def test_catalog_install_downloads(cfg_home, monkeypatch):
    rows = [{"id": "demo", "name": "Demo", "version": "1.0.0",
             "repo": "u/r", "asset": "demo.tool"}]
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda url=None: (True, "ok", rows))
    monkeypatch.setattr(commands.catalog_cmd.catalog, "asset_url",
                        lambda entry: "https://example.invalid/demo.tool")
    monkeypatch.setattr(commands.catalog_cmd.catalog, "download",
                        lambda entry, target: (True, "ok"))
    def fake_install(path, base):
        where = os.path.join(base, "demo")
        os.makedirs(where, exist_ok=True)
        with open(os.path.join(where, "__init__.py"), "w",
                  encoding="utf-8") as fh:
            fh.write("NAME = 'Demo'\n\ndef start():\n    return True\n")
        return {"ok": True, "message": "ok", "path": where,
                "id": "demo", "version": "1.0.0"}

    monkeypatch.setattr(commands.catalog_cmd.package, "install", fake_install)
    monkeypatch.setattr(commands.catalog_cmd.package, "check",
                        lambda path: (True, "ok", {"id": "demo",
                                                   "name": "Demo",
                                                   "version": "1.0.0"}))
    assert main(["catalog", "install", "demo"]) == 0


def _catalog_row_with_package(cfg_home, monkeypatch, tmp_path, tool_id="demo",
                              version="1.0.0"):
    from scrinium import catalog, package

    rows = [{"id": "demo", "name": "Demo", "version": "1.0.0",
             "repo": "u/r", "asset": "demo.tool"}]
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda url=None: (True, "ok", rows))
    monkeypatch.setattr(commands.catalog_cmd.catalog, "asset_url",
                        lambda entry: "https://example.invalid/demo.tool")

    source = tmp_path / "src" / tool_id
    source.mkdir(parents=True, exist_ok=True)
    (source / "__init__.py").write_text(
        "NAME = 'Demo'\n\n\ndef start():\n    return True\n", encoding="utf-8")
    (source / "tool.json").write_text(json.dumps(
        {"id": tool_id, "name": "Demo", "version": version}), encoding="utf-8")
    packed = tmp_path / "src" / f"{tool_id}.tool"
    package.pack(str(source), str(packed), version)

    def fake_download(entry, target):
        shutil.copyfile(str(packed), target)
        return True, "ok"

    monkeypatch.setattr(commands.catalog_cmd.catalog, "download", fake_download)
    return rows


def test_catalog_install_needs_confirm_to_replace(cfg_home, monkeypatch,
                                                  capsys):
    _catalog_row_with_package(cfg_home, monkeypatch, cfg_home)
    assert main(["catalog", "install", "demo"]) == 0

    assert main(["catalog", "install", "demo"]) == 2
    assert "--confirm" in capsys.readouterr().err

    assert main(["catalog", "install", "demo", "--confirm"]) == 0


def test_catalog_install_refuses_a_foreign_id(cfg_home, monkeypatch, capsys):
    _catalog_row_with_package(cfg_home, monkeypatch, cfg_home, tool_id="other")
    assert main(["catalog", "install", "demo"]) == 1
    assert "demo" in capsys.readouterr().err
    assert not (cfg_home / "scrinium" / "tools" / "other").exists()


def test_catalog_install_reports_a_checksum_mismatch(cfg_home, monkeypatch,
                                                     capsys):
    rows = [{"id": "demo", "name": "Demo", "version": "1.0.0",
             "repo": "u/r", "asset": "demo.tool", "sha256": "0" * 64}]
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda url=None: (True, "ok", rows))
    monkeypatch.setattr(commands.catalog_cmd.catalog, "asset_url",
                        lambda entry: "https://example.invalid/demo.tool")
    monkeypatch.setattr(commands.catalog_cmd.catalog, "download",
                        lambda entry, target: (False, "checksum_mismatch"))
    assert main(["catalog", "install", "demo"]) == 1
    assert "checksum" in capsys.readouterr().err


def test_catalog_install_reports_asset_lookup_error(cfg_home, monkeypatch,
                                                    capsys):
    rows = [{"id": "demo", "name": "Demo", "version": "1.0.0",
             "repo": "u/r", "asset": "demo.tool"}]
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda url=None: (True, "ok", rows))

    def missing_asset(entry):
        raise commands.catalog_cmd.catalog.Error("missing_asset")

    monkeypatch.setattr(commands.catalog_cmd.catalog, "asset_url", missing_asset)
    assert main(["catalog", "install", "demo"]) == 1
    captured = capsys.readouterr()
    assert "no download asset" in captured.out + captured.err


def test_catalog_unreachable(cfg_home, monkeypatch):
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda url=None: (False, "offline", []))
    assert main(["catalog"]) == 1


def test_runner_call_and_describe():
    mod = types.SimpleNamespace(check=lambda: (True, "fine"),
                                history=lambda: ["a", "b"])
    result = runner.call(types.SimpleNamespace(module=mod), "check", [])
    assert result["ok"] is True
    assert runner.describe(result) == "fine"
    assert runner.describe({"ok": True, "result": ["a", "b"]}) == '["a", "b"]'


def test_runner_missing_action():
    mod = types.SimpleNamespace()
    result = runner.call(types.SimpleNamespace(module=mod), "preview", [])
    assert result["ok"] is False


def test_runner_legacy_start_name():
    mod = types.SimpleNamespace(start=lambda: {"ok": True, "text": "alt"})
    assert runner.describe(
        runner.call(types.SimpleNamespace(module=mod), "start", [])) == "alt"


def test_runner_arity_guard():
    mod = types.SimpleNamespace(undo=lambda run_id: (True, run_id))
    result = runner.call(types.SimpleNamespace(module=mod), "undo", [])
    assert result["ok"] is False


def test_window_api_exposes_catalog_update(cfg_home, monkeypatch):
    from scrinium import bridge, window

    calls = []
    monkeypatch.setattr(bridge, "update_tool",
                        lambda ident: calls.append(ident) or {"ok": True})
    api = window.bridge_api()
    assert api.settings_catalog_update("demo") == {"ok": True}
    assert calls == ["demo"]
