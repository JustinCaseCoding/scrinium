"""The console commands, as an agent would use them."""

import json
import logging
import os
import shutil
import sys

import pytest

from scrinium import commands, package, settings as settings_mod

TOOL_SOURCE = '''\
NAME = "Demo Tool"
SETTINGS = {
    "file": (str, ".zip", "extension to collect"),
    "limit": (int, 3, "how many at most"),
    "ratio": (float, 1.5, "scale factor"),
    "enabled": (bool, True, "switch the tool on"),
}


def start(file=".zip", limit=3, ratio=1.5, enabled=True, dry=False):
    with open(os.path.join(SANDBOX, "ran.txt"), "a") as fh:
        fh.write(f"{file} {limit} {ratio} {enabled} {dry}\\n")
    return {"text": f"{'dry' if dry else 'moved'}: {limit} {file}",
            "actions": [("Undo", "u1")]}


def preview():
    return {"text": "would sort 2 files"}


def clean():
    return {"text": "cache dropped"}


def broken():
    return {"text": "no such button: nope", "error": True}


def tool_boom(key):
    raise ValueError(f"deep failure in {key}")


def run_action(key, **_settings):
    if key == "deep":
        tool_boom(key)
    return {"text": "ok"}


COMMANDS = {"clean": (clean, "drop the cache"),
            "broken": (broken, "always fails"),
            "deep": (tool_boom, "crashes hard")}
'''


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    cfg_home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_home))
    src = tmp_path / "src" / "scr_demo"
    src.mkdir(parents=True)
    (src / "tool.json").write_text(
        json.dumps({"id": "scr_demo", "name": "Demo Tool",
                    "version": "1.0.0"}), encoding="utf-8")
    (src / "__init__.py").write_text(
        "import os\nSANDBOX = " + json.dumps(str(tmp_path)) + "\n" +
        TOOL_SOURCE, encoding="utf-8")
    packed = str(tmp_path / "scr_demo.tool")
    package.pack(str(src), packed, "1.0.0")
    return {"tmp": tmp_path, "packed": packed, "cfg": cfg_home}


def call(capsys, argv):
    code = commands.dispatch(list(argv))
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def test_commands_list_is_machine_readable(capsys, sandbox):
    code, text = call(capsys, ["commands", "--json"])
    assert code == 0
    data = json.loads(text)
    names = {item["name"] for item in data["commands"]}
    assert {"run", "settings", "catalog", "tool"} <= names
    assert data["exit"]["2"].startswith("bad usage")
    for item in data["commands"]:
        assert item["usage"].startswith("scrinium ")


def test_commands_plain_text_has_columns(capsys, sandbox):
    code, text = call(capsys, ["commands"])
    assert code == 0
    assert "COMMAND" in text and "EXIT" in text
    assert "run [dry]" in text


def test_settings_changes_and_reloads(capsys, sandbox):
    code, text = call(capsys, ["settings", "theme", "dark"])
    assert code == 0
    assert "SETTING" in text and "dark" in text
    saved = settings_mod.Settings.load()
    assert saved.theme == "dark"


def test_settings_rejects_bad_values(capsys, sandbox):
    assert call(capsys, ["settings", "theme", "pink"])[0] == 2
    assert call(capsys, ["settings", "nonsense", "1"])[0] == 2


def test_settings_json(capsys, sandbox):
    code, text = call(capsys, ["settings", "--json"])
    assert code == 0
    data = json.loads(text)
    assert data["language"] in ("de", "en")
    assert data["theme"] in ("system", "dark", "light")


def test_install_lists_and_switches(capsys, sandbox):
    assert call(capsys, ["catalog", "install", sandbox["packed"]])[0] == 0
    code, text = call(capsys, ["catalog", "list"])
    assert code == 0
    assert "scr_demo" in text and "enabled" in text

    assert call(capsys, ["catalog", "disable", "scr_demo"])[0] == 0
    code, text = call(capsys, ["catalog", "list", "disabled"])
    assert text.strip() == "Disabled: scr_demo"

    code, text = call(capsys, ["catalog", "list", "enabled"])
    assert text.strip() == "Enabled: -"

    assert call(capsys, ["catalog", "enable", "scr_demo"])[0] == 0
    code, text = call(capsys, ["catalog", "list", "enabled"])
    assert text.strip() == "Enabled: scr_demo"


def test_run_needs_an_enabled_tool(capsys, sandbox):
    code, text = call(capsys, ["run"])
    assert code == 1
    assert "no enabled tools" in text


def test_run_writes_and_reports(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run"])
    assert code == 0
    assert "scr_demo" in text and "moved: 3 .zip" in text
    assert "[u1] Undo" in text
    assert (sandbox["tmp"] / "ran.txt").read_text().strip() == ".zip 3 1.5 True False"


def test_run_json(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run", "--json"])
    assert code == 0
    data = json.loads(text)
    assert data["dry"] is False
    assert data["tools"][0]["ok"] is True
    assert data["tools"][0]["actions"][0]["key"] == "u1"


def test_run_bad_setting_never_runs(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run", "scr_demo", "nonsense=1"])
    assert code == 2
    assert "unknown setting" in text
    assert not (sandbox["tmp"] / "ran.txt").exists()


def test_run_dry_uses_preview(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run", "dry"])
    assert code == 0
    assert "would sort 2 files" in text
    assert not (sandbox["tmp"] / "ran.txt").exists()


def test_run_uses_saved_settings(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    assert call(capsys, ["tool", "scr_demo", "file='.pdf'", "limit=7"])[0] == 0
    call(capsys, ["run", "scr_demo"])
    assert (sandbox["tmp"] / "ran.txt").read_text().strip() == "'.pdf' 7 1.5 True False"

    assert call(capsys, ["tool", "scr_demo", "file=.pdf", "limit=7"])[0] == 0
    call(capsys, ["run", "scr_demo"])
    assert (sandbox["tmp"] / "ran.txt").read_text().splitlines()[-1] == ".pdf 7 1.5 True False"


def test_tool_show_lists_settings_and_commands(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo"])
    assert code == 0
    assert "SETTING" in text and "limit" in text
    assert "clean" in text and "drop the cache" in text


def test_tool_command_and_unknown(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo", "clean"])
    assert code == 0 and "cache dropped" in text
    code, text = call(capsys, ["tool", "scr_demo", "nope"])
    assert code == 2 and "no command nope" in text
    assert "commands: broken, clean" in text
    assert "scrinium run scr_demo" in text


def test_catalog_works_offline_from_cache(capsys, sandbox, monkeypatch):
    call(capsys, ["catalog", "update"])
    def broken(*_a, **_k):
        raise OSError("network down")
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load", broken)
    code, text = call(capsys, ["catalog", "list"])
    assert code == 0
    assert "ID" in text


def test_update_offline_is_honest(capsys, sandbox, monkeypatch):
    call(capsys, ["catalog", "update"])
    def broken(*_a, **_k):
        raise OSError("network down")
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load", broken)
    code, text = call(capsys, ["catalog", "update"])
    assert code == 1
    assert "offline" in text


class Terminal:
    def __init__(self, answer):
        self.answer = answer

    def isatty(self):
        return True

    def readline(self):
        return self.answer + "\n"


def test_run_refuses_a_disabled_tool_without_a_terminal(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    call(capsys, ["catalog", "disable", "scr_demo"])
    code, text = call(capsys, ["run", "scr_demo"])
    assert code == 2
    assert "scr_demo is disabled" in text
    assert "--force" in text
    assert not (sandbox["tmp"] / "ran.txt").exists()


def test_run_asks_on_a_terminal(capsys, sandbox, monkeypatch):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    call(capsys, ["catalog", "disable", "scr_demo"])

    monkeypatch.setattr(sys, "stdin", Terminal("n"))
    code, text = call(capsys, ["run", "scr_demo"])
    assert code == 2 and "Continue anyway?" in text
    assert not (sandbox["tmp"] / "ran.txt").exists()

    monkeypatch.setattr(sys, "stdin", Terminal("y"))
    code, text = call(capsys, ["run", "scr_demo"])
    assert code == 0
    assert (sandbox["tmp"] / "ran.txt").exists()


def test_run_force_skips_the_question(capsys, sandbox, monkeypatch):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    call(capsys, ["catalog", "disable", "scr_demo"])
    monkeypatch.setattr(sys, "stdin", Terminal("n"))
    code, text = call(capsys, ["run", "scr_demo", "--force"])
    assert code == 0
    assert "Continue anyway?" not in text
    assert (sandbox["tmp"] / "ran.txt").exists()


def test_run_exits_one_when_a_tool_raises(capsys, sandbox, monkeypatch):
    from scrinium import runner

    call(capsys, ["catalog", "install", sandbox["packed"]])
    monkeypatch.setattr(
        runner, "call",
        lambda *a, **k: {"ok": False,
                         "error": "AttributeError: 'Settings' object has no "
                                  "attribute 'downloads_folder'"})
    code, text = call(capsys, ["run", "dry", "--json"])
    assert code == 1
    data = json.loads(text)
    assert data["tools"][0]["ok"] is False
    assert "downloads_folder" in data["tools"][0]["text"]


def test_run_json_keeps_the_traceback_of_a_crash(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run", "--json", "scr_demo", "action=deep"])
    data = json.loads(text)
    assert code == 1
    assert data["tools"][0]["ok"] is False
    assert "deep failure" in data["tools"][0]["text"]
    assert "Traceback (most recent call last)" in data["tools"][0]["trace"]
    assert "tool_boom" in data["tools"][0]["trace"]


def test_tool_run_logs_the_crash(capsys, sandbox, caplog):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    with caplog.at_level(logging.ERROR):
        code, _text = call(capsys, ["run", "scr_demo", "action=deep"])
    assert code == 1
    assert "deep failure" in caplog.text


def test_run_json_reports_disabled(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    call(capsys, ["catalog", "disable", "scr_demo"])
    code, text = call(capsys, ["run", "--json", "scr_demo"])
    assert code == 2
    assert json.loads(text)["error"] == "disabled"


def test_offline_install_uses_cached_package(capsys, sandbox, monkeypatch):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    call(capsys, ["catalog", "uninstall", "scr_demo", "--purge"])
    cache = sandbox["cfg"] / "scrinium" / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / "scr_demo-1.0.0.tool"
    target.write_bytes(open(sandbox["packed"], "rb").read())

    def broken(*_a, **_k):
        raise OSError("network down")
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load", broken)
    code, text = call(capsys, ["catalog", "install", "scr_demo"])
    assert code == 0
    assert "cache" in text
    assert (sandbox["cfg"] / "scrinium" / "tools" / "scr_demo").is_dir()
    assert settings_mod.Settings.load().own_tools == []


def test_pack_accepts_underscored_ids(tmp_path):
    src = tmp_path / "src" / "scr_background_randomizer"
    src.mkdir(parents=True)
    (src / "tool.json").write_text(
        json.dumps({"id": "scr_background_randomizer",
                    "name": "Randomizer", "version": "0.1.0"}),
        encoding="utf-8")
    (src / "__init__.py").write_text("def start():\n    return {}\n",
                                     encoding="utf-8")
    out_file = tmp_path / "p.tool"
    package.pack(str(src), str(out_file), "0.1.0")
    ok, message, manifest = package.check(str(out_file))
    assert ok, message
    assert manifest["id"] == "scr_background_randomizer"


def test_pack_rejects_odd_ids(tmp_path):
    src = tmp_path / "src" / "x"
    src.mkdir(parents=True)
    (src / "tool.json").write_text(
        json.dumps({"id": "Scr Demo!", "name": "X", "version": "1"}),
        encoding="utf-8")
    (src / "__init__.py").write_text("def start():\n    return {}\n",
                                     encoding="utf-8")
    out_file = tmp_path / "p.tool"
    package.pack(str(src), str(out_file), "1")
    ok, message, payload = package.check(str(out_file))
    assert not ok
    assert message == "incomplete_manifest"
    assert payload["field"] == "id"


def _offline_catalog(monkeypatch, rows):
    """Behaves like an unreachable network: the disk copy is used."""
    cache = os.path.join(commands.catalog_cmd.settings_mod.config_dir(),
                         "cache")
    os.makedirs(cache, exist_ok=True)
    with open(os.path.join(cache, "catalog.json"), "w", encoding="utf-8") as fh:
        json.dump({"tools": rows}, fh)
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda *a, **k: (False, "net", []))


def _fake_catalog(monkeypatch, repo="JustinCaseCoding/SCR_demo", offline=True):
    rows = [{"id": "scr_demo", "repo": repo, "version": "1.0.0",
             "name": "Demo Tool"}]
    if offline:
        _offline_catalog(monkeypatch, rows)
    else:
        monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                            lambda *a, **k: (True, "online", rows))
    monkeypatch.setattr(commands.catalog_cmd.catalog, "asset_url", lambda row: "")
    return rows


def _keep_package(sandbox):
    cache = sandbox["cfg"] / "scrinium" / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(sandbox["packed"], cache / "scr_demo-1.0.0.tool")


@pytest.mark.parametrize("name", ["scr_demo", "SCR_demo",
                                  "justincasecoding/SCR_demo", "SCR_demo.tool"])
def test_install_takes_id_and_repo_name(capsys, sandbox, monkeypatch, name):
    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    code, text = call(capsys, ["catalog", "install", name])
    assert code == 0, text
    assert "installed scr_demo" in text
    assert "(cache)" in text


def test_install_names_the_known_ids(capsys, sandbox, monkeypatch):
    _fake_catalog(monkeypatch)
    code, text = call(capsys, ["catalog", "install", "nothing_like_this"])
    assert code == 2
    assert "no such entry: nothing_like_this" in text
    assert "known ids: scr_demo" in text


def test_uninstall_takes_the_repo_name(capsys, sandbox, monkeypatch):
    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    code, text = call(capsys, ["catalog", "uninstall", "SCR_demo"])
    assert code == 0, text
    assert "uninstalled scr_demo, files kept" in text
    folder = sandbox["cfg"] / "scrinium" / "tools" / "scr_demo"
    assert folder.is_dir(), "a plain uninstall keeps the files"


def test_uninstall_shares_one_path_with_the_window(capsys, sandbox,
                                                   monkeypatch):
    from scrinium import bridge

    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    folder = sandbox["cfg"] / "scrinium" / "tools" / "scr_demo"
    state = bridge.state()
    assert [t["id"] for t in state["tools"]] == ["scr_demo"]

    code, text = call(capsys, ["catalog", "uninstall", "scr_demo"])
    assert code == 0, text
    assert "files kept" in text
    assert folder.is_dir()
    state = bridge.state()
    assert state["tools"] == [], "the window must not show a removed tool"
    assert settings_mod.Settings.load().own_tools == []


def test_uninstall_keeps_a_folder_outside_the_tools_dir(capsys, sandbox,
                                                        tmp_path):
    from scrinium import bridge

    outside = tmp_path / "somewhere" / "scr_outside"
    outside.mkdir(parents=True)
    (outside / "tool.json").write_text(
        json.dumps({"id": "scr_outside", "name": "Outside",
                    "version": "1.0.0"}), encoding="utf-8")
    (outside / "__init__.py").write_text(
        "NAME = 'Outside'\n\n\ndef start():\n    return {'text': 'ok'}\n",
        encoding="utf-8")
    cfg = settings_mod.Settings.load()
    assert cfg.tool_add(str(outside)) == "ok"
    cfg.save()

    plan = settings_mod.uninstall_tool(str(outside), "scr_outside", True)
    assert plan["listed"] is True
    assert settings_mod.apply_delete(plan, True) is False
    assert outside.is_dir(), "a folder the user picked is never deleted"
    assert settings_mod.Settings.load().own_tools == []
    assert "scr_outside" not in settings_mod.removed_tools()


def test_window_uninstall_purges_and_reports_what_stayed(capsys, sandbox,
                                                         monkeypatch):
    from scrinium import bridge

    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    folder = sandbox["cfg"] / "scrinium" / "tools" / "scr_demo"
    result = bridge.remove_tool("scr_demo")
    assert result["ok"] is True
    assert result["deleted"] is True
    assert result["tools"] == []
    assert not folder.exists()
    assert settings_mod.Settings.load().own_tools == []


def test_settings_remove_reports_kept_files(capsys, sandbox, tmp_path):
    from scrinium import bridge

    outside = tmp_path / "elsewhere" / "scr_keep"
    outside.mkdir(parents=True)
    (outside / "tool.json").write_text(
        json.dumps({"id": "scr_keep", "name": "Keep", "version": "1.0.0"}),
        encoding="utf-8")
    (outside / "__init__.py").write_text(
        "NAME = 'Keep'\n\n\ndef start():\n    return {'text': 'ok'}\n",
        encoding="utf-8")
    cfg = settings_mod.Settings.load()
    assert cfg.tool_add(str(outside)) == "ok"
    cfg.save()

    result = bridge.settings_tool_remove(str(outside))
    assert result["ok"] is True
    assert result["deleted"] is False
    assert outside.is_dir()
    assert result["own_tools"] == []
    assert "scr_keep" not in settings_mod.removed_tools()



def test_uninstall_purge_deletes_a_folder_left_behind(capsys, sandbox,
                                                      monkeypatch):
    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    folder = sandbox["cfg"] / "scrinium" / "tools" / "scr_demo"
    assert folder.is_dir()
    assert call(capsys, ["catalog", "uninstall", "scr_demo"])[0] == 0
    assert folder.is_dir()

    code, text = call(capsys, ["catalog", "uninstall", "scr_demo", "--purge"])
    assert code == 0, text
    assert "uninstalled scr_demo, files deleted" in text
    assert not folder.exists()
    saved = json.loads((sandbox["cfg"] / "scrinium" / "config.json")
                       .read_text(encoding="utf-8"))
    assert "scr_demo" not in saved.get("tools_enabled", {})


def test_a_kept_uninstall_stays_hidden_and_can_be_installed_again(
        capsys, sandbox, monkeypatch):
    from scrinium import bridge, core

    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    assert call(capsys, ["catalog", "uninstall", "scr_demo"])[0] == 0
    folder = sandbox["cfg"] / "scrinium" / "tools" / "scr_demo"
    assert folder.is_dir()

    assert core.find_tools() == []
    assert bridge.state()["tools"] == []
    code, text = call(capsys, ["catalog", "list"])
    assert code == 0, text
    assert "installed" not in text
    saved = json.loads((sandbox["cfg"] / "scrinium" / "config.json")
                       .read_text(encoding="utf-8"))
    assert "scr_demo" in saved.get("tools_removed", [])

    assert call(capsys, ["catalog", "install", "scr_demo", "--confirm"])[0] == 0
    saved = json.loads((sandbox["cfg"] / "scrinium" / "config.json")
                       .read_text(encoding="utf-8"))
    assert "scr_demo" not in saved.get("tools_removed", [])
    assert [t["id"] for t in bridge.state()["tools"]] == ["scr_demo"]
    assert call(capsys, ["run", "scr_demo"])[0] == 0


def test_uninstall_drops_the_enabled_flag(capsys, sandbox, monkeypatch):
    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    assert call(capsys, ["catalog", "uninstall", "scr_demo", "--purge"])[0] == 0
    saved = json.loads((sandbox["cfg"] / "scrinium" / "config.json")
                       .read_text(encoding="utf-8"))
    assert "scr_demo" not in saved.get("tools_enabled", {})


def test_catalog_list_names_the_installed_version(capsys, sandbox, monkeypatch):
    rows = _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    rows[0]["version"] = "2.0.0"
    _offline_catalog(monkeypatch, rows)
    code, text = call(capsys, ["catalog", "list"])
    assert code == 0, text
    assert "1.0.0" in text
    assert "2.0.0" not in text


def test_install_says_a_missing_path_is_a_missing_file(capsys, sandbox,
                                                       monkeypatch):
    _fake_catalog(monkeypatch)
    missing = str(sandbox["tmp"] / "nope.tool")
    code, text = call(capsys, ["catalog", "install", missing])
    assert code == 2
    assert "no such file: " + missing in text
    assert "known ids" not in text


def test_install_keeps_a_bare_name_an_id(capsys, sandbox, monkeypatch):
    _fake_catalog(monkeypatch)
    code, text = call(capsys, ["catalog", "install", "nothing_like_this"])
    assert code == 2
    assert "no such file" not in text


def test_a_failed_action_keeps_the_tool_text(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo", "broken"])
    assert code == 1, text
    assert "no such button: nope" in text
    assert "tool failed" not in text


def test_describe_prefers_the_tool_text_over_the_generic_word():
    from scrinium import runner
    failed = runner._result({"text": "no such button: nope", "error": True})
    assert failed["ok"] is False
    assert runner.describe(failed) == "no such button: nope"


def test_describe_keeps_an_error_string():
    from scrinium import runner
    failed = runner._result({"error": "port 8080 is taken"})
    assert runner.describe(failed) == "port 8080 is taken"
    assert failed["error"] == "port 8080 is taken"


def test_describe_says_tool_failed_without_a_reason():
    from scrinium import runner
    assert runner.describe(runner._result({"error": True})) == "tool failed"


def test_catalog_list_shows_the_manifest_name(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["catalog", "list"])
    assert code == 0, text
    assert "Demo Tool" in text


def test_catalog_desc_shows_the_manifest_name(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["catalog", "desc", "scr_demo"])
    assert code == 0, text
    assert "Demo Tool" in text


def test_tool_names_a_settings_file_only_when_it_exists(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo"])
    assert code == 0, text
    assert "nothing stored yet" in text

    from scrinium import runner
    store = runner.settings_path("scr_demo")
    os.makedirs(os.path.dirname(store), exist_ok=True)
    with open(store, "w", encoding="utf-8") as fh:
        fh.write("{}")
    code, text = call(capsys, ["tool", "scr_demo"])
    assert code == 0, text
    assert "file  " + store in text
    assert "nothing stored yet" not in text


def _pack_write_tool(tmp_path, name, marker):
    src = tmp_path / name
    src.mkdir(parents=True)
    (src / "tool.json").write_text(
        json.dumps({"id": name, "name": name, "version": "1.0.0"}),
        encoding="utf-8")
    (src / "__init__.py").write_text(
        f'NAME = "{name}"\n'
        "def start():\n"
        f"    with open({str(marker)!r}, 'a') as fh:\n"
        "        fh.write('ran\\n')\n"
        '    return {"text": "ran"}\n',
        encoding="utf-8")
    packed = str(tmp_path / (name + ".tool"))
    package.pack(str(src), packed, "1.0.0")
    return packed


def test_run_dry_skips_tool_without_preview(capsys, sandbox, tmp_path):
    marker = tmp_path / "ran_no_preview.txt"
    packed = _pack_write_tool(tmp_path, "write_tool", marker)
    assert call(capsys, ["catalog", "install", packed])[0] == 0
    code, text = call(capsys, ["run", "dry"])
    assert code == 0, text
    assert "Dry run" in text
    assert not marker.exists()


def test_run_dry_refuses_actions(capsys, sandbox, tmp_path):
    marker = tmp_path / "ran_action.txt"
    packed = _pack_write_tool(tmp_path, "action_tool", marker)
    assert call(capsys, ["catalog", "install", packed])[0] == 0
    code, text = call(capsys, ["run", "dry", "action_tool", "action=u1"])
    assert code == 2, text
    assert "dry mode does not execute actions" in text
    assert not marker.exists()


def test_literal_keeps_text_as_text():
    from scrinium import runner

    assert runner.literal("007") == "007"
    assert runner.literal("3") == "3"
    assert runner.literal("true") == "true"


def test_parse_words_casts_by_declared_type():
    from scrinium import runner

    schema = {
        "file": (str, ".zip", ""),
        "limit": (int, 3, ""),
        "ratio": (float, 1.5, ""),
        "enabled": (bool, True, ""),
    }
    pairs, rest, bad = runner.parse_words(
        ["file=007.docx", "limit=10", "ratio=2.5", "enabled=off", "clean"],
        schema)
    assert pairs == {"file": "007.docx", "limit": 10, "ratio": 2.5,
                     "enabled": False}
    assert rest == ["clean"] and bad == {}


def test_parse_words_reports_values_that_do_not_fit():
    from scrinium import runner

    schema = {"limit": (int, 3, ""), "ratio": (float, 1.5, ""),
              "enabled": (bool, True, "")}
    pairs, rest, bad = runner.parse_words(
        ["limit=abc", "ratio=nan", "enabled=maybe"], schema)
    assert pairs == {} and rest == []
    assert set(bad) == {"limit", "ratio", "enabled"}
    assert bad["limit"] == {"value": "abc", "kind": "int"}
    assert bad["enabled"] == {"value": "maybe", "kind": "bool"}


@pytest.mark.parametrize("word,expected", [
    ("1", True), ("true", True), ("TRUE", True), ("on", True), ("yes", True),
    ("y", True), ("t", True),
    ("0", False), ("false", False), ("OFF", False), ("no", False),
    ("n", False), ("f", False),
])
def test_write_settings_accepts_true_and_false_words(capsys, sandbox, word,
                                                     expected):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo", "enabled=" + word])
    assert code == 0, text
    from scrinium import runner
    saved = json.loads(open(runner.settings_path("scr_demo"),
                            encoding="utf-8").read())
    assert saved["enabled"] is expected


@pytest.mark.parametrize("word", ["maybe", "2", "", "nope"])
def test_write_settings_refuses_unknown_words(capsys, sandbox, word):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo", "enabled=" + word])
    assert code == 2, text
    assert "expects a bool" in text
    from scrinium import runner
    assert not os.path.exists(runner.settings_path("scr_demo"))


def test_write_settings_keeps_text_uncast(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    assert call(capsys, ["tool", "scr_demo", "file=007"])[0] == 0
    assert call(capsys, ["run", "scr_demo"])[0] == 0
    assert (sandbox["tmp"] / "ran.txt").read_text().strip() == \
        "007 3 1.5 True False"


def test_write_settings_refuses_a_bad_number(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo", "limit=lots"])
    assert code == 2, text
    assert "expects a int" in text
    assert "limit" in text
    assert not (sandbox["tmp"] / "ran.txt").exists()


def test_tool_command_uses_typed_settings(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["tool", "scr_demo", "clean"])
    assert code == 0, text
    assert "cache dropped" in text
    code, text = call(capsys, ["tool", "scr_demo", "clean", "limit=99"])
    assert code == 1, text
    assert "has no setting limit" in text


def test_run_casts_values_to_the_declared_type(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run", "scr_demo", "limit=10", "enabled=no"])
    assert code == 0, text
    assert (sandbox["tmp"] / "ran.txt").read_text().strip() == \
        ".zip 10 1.5 False False"


def test_run_reports_a_bad_value_before_running(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run", "scr_demo", "limit=ten"])
    assert code == 2, text
    assert "expects a int" in text
    assert not (sandbox["tmp"] / "ran.txt").exists()


def test_run_json_reports_a_bad_value(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    code, text = call(capsys, ["run", "scr_demo", "limit=ten", "--json"])
    assert code == 2, text
    data = json.loads(text)
    assert data["error"] == "bad_request"
    assert "limit" in data["problems"][0]["error"]


def test_write_settings_is_atomic(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    from scrinium import runner, util

    calls = []
    real = util.atomic_write_json

    def spy(path, obj):
        calls.append(path)
        return real(path, obj)

    original = util.atomic_write_json
    util.atomic_write_json = spy
    try:
        assert call(capsys, ["tool", "scr_demo", "limit=4"])[0] == 0
    finally:
        util.atomic_write_json = original
    assert calls == [runner.settings_path("scr_demo")]
    folder = os.path.dirname(runner.settings_path("scr_demo"))
    assert not [name for name in os.listdir(folder)
                if name.startswith(".tmp_")]
    written = runner.read_settings(runner.load("scr_demo"), "scr_demo")
    assert written["limit"] == 4


def test_the_console_and_the_window_start_a_tool_the_same_way(
        capsys, sandbox, monkeypatch):
    from scrinium import bridge, runner

    call(capsys, ["catalog", "install", sandbox["packed"]])
    assert call(capsys, ["tool", "scr_demo", "file=.pdf", "limit=7"])[0] == 0
    call(capsys, ["run", "scr_demo"])
    from_cli = (sandbox["tmp"] / "ran.txt").read_text().splitlines()[-1]
    started = bridge.start_tool("scr_demo")
    assert started["error"] is False
    from_window = (sandbox["tmp"] / "ran.txt").read_text().splitlines()[-1]
    assert started["text"] == "moved: 7 .pdf"
    assert from_window == from_cli == ".pdf 7 1.5 True False"


def test_a_console_override_beats_the_saved_setting(capsys, sandbox):
    call(capsys, ["catalog", "install", sandbox["packed"]])
    assert call(capsys, ["tool", "scr_demo", "limit=7"])[0] == 0
    assert call(capsys, ["run", "scr_demo", "limit=2"])[0] == 0
    assert (sandbox["tmp"] / "ran.txt").read_text().splitlines()[-1] == \
        ".zip 2 1.5 True False"


def test_a_tool_without_keywords_drops_the_saved_settings(
        capsys, tmp_path, monkeypatch):
    from scrinium import runner

    cfg_home = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_home))
    src = tmp_path / "plain_tool"
    src.mkdir(parents=True)
    (src / "tool.json").write_text(
        json.dumps({"id": "plain_tool", "name": "Plain", "version": "1.0.0"}),
        encoding="utf-8")
    (src / "__init__.py").write_text(
        "NAME = 'Plain'\n"
        "SETTINGS = {'file': (str, '.zip', 'extension')}\n"
        "def start():\n"
        "    return {'text': 'plain'}\n",
        encoding="utf-8")
    packed = str(tmp_path / "plain_tool.tool")
    package.pack(str(src), packed, "1.0.0")
    assert call(capsys, ["catalog", "install", packed])[0] == 0
    tool = runner.load("plain_tool")
    assert runner.write_settings(tool, "plain_tool", {"file": ".tar"})["ok"]
    code, text = call(capsys, ["run", "plain_tool"])
    assert code == 0, text
    assert "plain" in text


def test_online_copy_wins_over_the_old_disk_copy(capsys, sandbox, monkeypatch):
    from scrinium.commands import shared

    rows = _fake_catalog(monkeypatch, offline=False)
    rows[0]["version"] = "2.0.0"
    stale = sandbox["cfg"] / "scrinium" / "cache" / "catalog.json"
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text(json.dumps({"tools": [{"id": "scr_demo",
                                             "name": "Old Demo",
                                             "version": "1.0.0"}]}),
                     encoding="utf-8")
    ok, source, loaded = shared._catalog_rows()
    assert (ok, source) == (True, "online")
    assert loaded[0]["version"] == "2.0.0"
    assert json.loads(stale.read_text(encoding="utf-8"))["tools"][0]["version"] == "2.0.0"


def test_a_failed_fetch_falls_back_to_the_disk_copy(sandbox, monkeypatch):
    from scrinium.commands import shared

    _fake_catalog(monkeypatch, offline=False)
    assert shared._catalog_rows()[1] == "online"
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda *a, **k: (False, "net", []))
    ok, source, rows = shared._catalog_rows()
    assert (ok, source) == (True, "cache")
    assert [row["id"] for row in rows] == ["scr_demo"]


def test_cached_package_refuses_another_version(sandbox):
    from scrinium.commands import shared

    cache = sandbox["cfg"] / "scrinium" / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    old = cache / "scr_demo-1.0.0.tool"
    old.write_bytes(open(sandbox["packed"], "rb").read())
    assert shared._cached_package("scr_demo", "1.0.0") == str(old)
    assert shared._cached_package("scr_demo", "2.0.0") == ""
    assert shared._cached_package("scr_demo") == str(old)


def test_cached_package_checks_the_plain_name_version(sandbox):
    from scrinium.commands import shared

    cache = sandbox["cfg"] / "scrinium" / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    plain = cache / "scr_demo.tool"
    plain.write_bytes(open(sandbox["packed"], "rb").read())
    assert shared._cached_package("scr_demo", "1.0.0") == str(plain)
    assert shared._cached_package("scr_demo", "2.0.0") == ""


def test_online_install_downloads_instead_of_using_an_old_package(
        capsys, sandbox, monkeypatch):
    rows = _fake_catalog(monkeypatch, offline=False)
    rows[0]["version"] = "2.0.0"
    _keep_package(sandbox)
    seen = []

    def download(entry, target):
        seen.append(entry["version"])
        shutil.copyfile(sandbox["packed"], target)
        return True, "ok"

    monkeypatch.setattr(commands.catalog_cmd.catalog, "asset_url",
                        lambda entry: "https://example.invalid/scr_demo.tool")
    monkeypatch.setattr(commands.catalog_cmd.catalog, "download", download)
    code, text = call(capsys, ["catalog", "install", "scr_demo"])
    assert code == 0, text
    assert seen == ["2.0.0"]


def test_offline_install_takes_only_the_listed_version(capsys, sandbox,
                                                       monkeypatch):
    rows = _fake_catalog(monkeypatch)
    rows[0]["version"] = "2.0.0"
    cache = sandbox["cfg"] / "scrinium" / "cache" / "catalog.json"
    cache.write_text(json.dumps({"tools": rows}), encoding="utf-8")
    _keep_package(sandbox)
    code, text = call(capsys, ["catalog", "install", "scr_demo"])
    assert code != 0
    assert settings_mod.Settings.load().own_tools == []


def _serve_package(monkeypatch, tmp_path, version, rows_version=None,
                   tool_id="demo"):
    from scrinium import catalog, package as pkg

    rows = [{"id": tool_id, "name": "Demo", "version": rows_version or version,
             "repo": "u/r", "asset": f"{tool_id}.tool"}]
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda *a, **k: (True, "online", rows))
    monkeypatch.setattr(commands.catalog_cmd.catalog, "asset_url",
                        lambda entry: "https://example.invalid/x.tool")
    source = tmp_path / "src" / f"{tool_id}-{version}"
    source.mkdir(parents=True, exist_ok=True)
    (source / "__init__.py").write_text(
        f"NAME = 'Demo'\nVERSION = {version!r}\n\n\ndef start():\n"
        "    return {'text': 'ok'}\n", encoding="utf-8")
    (source / "tool.json").write_text(json.dumps(
        {"id": tool_id, "name": "Demo", "version": version}), encoding="utf-8")
    packed = tmp_path / f"{tool_id}-{version}.tool"
    pkg.pack(str(source), str(packed), version)
    monkeypatch.setattr(commands.catalog_cmd.catalog, "download",
                        lambda entry, target: (shutil.copyfile(str(packed),
                                                               target) or True,
                                               "ok"))
    return rows


def test_upgrade_replaces_an_old_install_and_prints_old_new(
        capsys, sandbox, monkeypatch):
    _serve_package(monkeypatch, sandbox["tmp"], "1.0.0")
    assert call(capsys, ["catalog", "install", "demo"])[0] == 0
    _serve_package(monkeypatch, sandbox["tmp"], "2.0.0")
    code, text = call(capsys, ["catalog", "upgrade"])
    assert code == 0, text
    assert "demo: 1.0.0 -> 2.0.0" in text
    manifest = json.loads((sandbox["cfg"] / "scrinium" / "tools" / "demo" /
                           "tool.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "2.0.0"


def test_upgrade_names_one_tool_and_reports_json(capsys, sandbox, monkeypatch):
    _serve_package(monkeypatch, sandbox["tmp"], "1.0.0")
    assert call(capsys, ["catalog", "install", "demo"])[0] == 0
    _serve_package(monkeypatch, sandbox["tmp"], "2.0.0")
    code, text = call(capsys, ["catalog", "upgrade", "demo", "--json"])
    assert code == 0, text
    data = json.loads(text)
    assert data["updated"] == 1
    assert data["tools"] == [{"id": "demo", "old": "1.0.0", "new": "2.0.0"}]


def test_upgrade_says_when_everything_is_current(capsys, sandbox, monkeypatch):
    _serve_package(monkeypatch, sandbox["tmp"], "1.0.0")
    assert call(capsys, ["catalog", "install", "demo"])[0] == 0
    code, text = call(capsys, ["catalog", "upgrade"])
    assert code == 0, text
    assert "already at the catalogue version" in text


def test_upgrade_is_offline_when_the_catalogue_is_unreachable(
        capsys, sandbox, monkeypatch):
    _serve_package(monkeypatch, sandbox["tmp"], "1.0.0")
    assert call(capsys, ["catalog", "install", "demo"])[0] == 0
    monkeypatch.setattr(commands.catalog_cmd.catalog, "load",
                        lambda *a, **k: (False, "net", []))
    code, text = call(capsys, ["catalog", "upgrade"])
    assert code == 1
    assert "offline" in text


def test_upgrade_refuses_an_unknown_id(capsys, sandbox, monkeypatch):
    _serve_package(monkeypatch, sandbox["tmp"], "1.0.0")
    code, text = call(capsys, ["catalog", "upgrade", "ghost"])
    assert code == 2
    assert "no such entry: ghost" in text


def test_reinstall_says_replaced_not_already_installed(capsys, sandbox,
                                                      monkeypatch):
    _serve_package(monkeypatch, sandbox["tmp"], "1.0.0")
    assert call(capsys, ["catalog", "install", "demo"])[0] == 0
    code, text = call(capsys, ["catalog", "install", "demo", "--confirm"])
    assert code == 0, text
    assert "replaced demo: 1.0.0 -> 1.0.0" in text
    assert "already installed" not in text


def test_run_sees_a_hand_copied_tool(capsys, sandbox):
    from scrinium import bridge, core, services

    hand = sandbox["cfg"] / "scrinium" / "tools" / "_hand"
    hand.mkdir(parents=True)
    (hand / "tool.json").write_text(
        json.dumps({"id": "hand", "name": "Hand", "version": "1.0.0"}),
        encoding="utf-8")
    (hand / "__init__.py").write_text(
        "NAME = 'Hand'\n\ndef start():\n    return {'text': 'copied'}\n",
        encoding="utf-8")

    assert [t.id for t in core.find_tools()] == ["hand"]
    code, text = call(capsys, ["run", "hand"])
    assert code == 0, text
    assert "copied" in text
    assert settings_mod.Settings.load().own_tools == []
    assert [row["id"] for row in services.own_entries()] == ["hand"]
    assert [row["id"] for row in bridge.settings_read()["tools"]] == ["hand"]


def test_catalog_install_does_not_store_the_tool_in_own_tools(
        capsys, sandbox, monkeypatch):
    _fake_catalog(monkeypatch)
    _keep_package(sandbox)
    assert call(capsys, ["catalog", "install", "scr_demo"])[0] == 0
    saved = json.loads((sandbox["cfg"] / "scrinium" / "config.json")
                       .read_text(encoding="utf-8"))
    assert saved["own_tools"] == []
    assert (sandbox["cfg"] / "scrinium" / "tools" / "scr_demo" / "tool.json").is_file()


def test_tool_id_comes_from_the_validated_manifest(capsys, sandbox):
    from scrinium import core, runner

    folder = sandbox["cfg"] / "scrinium" / "tools" / "_renamed"
    folder.mkdir(parents=True)
    (folder / "tool.json").write_text(
        json.dumps({"id": "real_id", "name": "Real", "version": "1.0.0"}),
        encoding="utf-8")
    (folder / "__init__.py").write_text(
        "NAME = 'Real'\n\ndef start():\n    return {'text': 'from manifest'}\n",
        encoding="utf-8")

    tools = core.find_tools()
    assert [t.id for t in tools] == ["real_id"]
    assert runner.load("real_id") is not None
    assert runner.load("renamed") is not None
    code, text = call(capsys, ["run", "real_id"])
    assert code == 0, text
    assert "from manifest" in text

    bad = sandbox["cfg"] / "scrinium" / "tools" / "odd"
    bad.mkdir(parents=True)
    (bad / "tool.json").write_text(
        json.dumps({"id": "Not An Id!", "name": "Odd", "version": "1.0.0"}),
        encoding="utf-8")
    (bad / "__init__.py").write_text("def start():\n    return {}\n",
                                     encoding="utf-8")
    assert "odd" in [t.id for t in core.find_tools()]


PROGRESS_TOOL = '''
NAME = "Long"
def start(progress=None, cancelled=None):
    if progress:
        progress(1, 3)
        progress(2, 3)
    if cancelled and cancelled():
        return {"text": "stopped early", "data": {"cancelled": True}}
    if progress:
        progress(3, 3)
    return {"text": "all done"}
'''


def _progress_package(sandbox, name="long_tool"):
    src = sandbox["tmp"] / "src" / name
    src.mkdir(parents=True)
    (src / "tool.json").write_text(
        json.dumps({"id": name, "name": name, "version": "1.0.0"}),
        encoding="utf-8")
    (src / "__init__.py").write_text(PROGRESS_TOOL, encoding="utf-8")
    packed = str(sandbox["tmp"] / (name + ".tool"))
    package.pack(str(src), packed, "1.0.0")
    return packed


def test_run_prints_progress_steps_on_stderr(capsys, sandbox):
    packed = _progress_package(sandbox)
    assert call(capsys, ["catalog", "install", packed])[0] == 0
    capsys.readouterr()
    code, text = call(capsys, ["run", "long_tool"])
    assert code == 0, text
    assert "all done" in text
    assert "long_tool 1/3" in text
    assert "long_tool 2/3" in text
    assert "long_tool 3/3" in text


def test_run_json_keeps_progress_off_stdout(capsys, sandbox):
    packed = _progress_package(sandbox)
    assert call(capsys, ["catalog", "install", packed])[0] == 0
    code, text = call(capsys, ["run", "--json", "long_tool"])
    assert code == 0, text
    data = json.loads(text)
    assert data["tools"][0]["ok"] is True
    assert "/3" not in text


def test_the_window_can_ask_a_running_tool_to_stop(tmp_path, monkeypatch):
    import threading

    from scrinium import bridge, runner, services

    cfg = tmp_path / "cfg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg))
    root = cfg / "scrinium" / "tools"
    root.mkdir(parents=True)
    folder = root / "stoppable"
    folder.mkdir()
    (folder / "tool.json").write_text(
        json.dumps({"id": "stoppable", "name": "Stoppable",
                    "version": "1.0.0"}), encoding="utf-8")
    (folder / "__init__.py").write_text(
        "import threading\n"
        "ENTERED = threading.Event()\n"
        "def start(cancelled=None):\n"
        "    ENTERED.set()\n"
        "    while not (cancelled and cancelled()):\n"
        "        threading.Event().wait(0.01)\n"
        "    return {'text': 'was cancelled'}\n", encoding="utf-8")

    loaded = runner.load("stoppable")
    assert loaded is not None and loaded.module is not None
    results = {}
    thread = threading.Thread(
        target=lambda: results.update(bridge.start_tool("stoppable")))
    thread.start()
    assert loaded.module.ENTERED.wait(5)
    assert bridge.cancel_tool()["cancelling"] is True
    thread.join(5)
    assert not thread.is_alive()
    assert results["text"] == "was cancelled"
    assert services.request_cancel() is False


def test_runner_hands_progress_only_to_a_start_that_asks_for_it():
    import types

    from scrinium import runner

    seen = {}

    def plain():
        return {"text": "plain"}

    def asking(progress=None, cancelled=None):
        progress(1, 2)
        seen["asked"] = cancelled()
        return {"text": "asked"}

    steps = []
    plain_tool = types.SimpleNamespace(module=types.SimpleNamespace(start=plain))
    assert runner.call(plain_tool, "start", [], progress=steps.append)["ok"]
    assert steps == []

    asking_tool = types.SimpleNamespace(module=types.SimpleNamespace(start=asking))
    assert runner.call(asking_tool, "start", [], progress=lambda d, t: steps.append((d, t)),
                       cancel=lambda: False)["ok"]
    assert steps == [(1, 2)]
    assert seen["asked"] is False
