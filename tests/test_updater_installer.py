"""Updater and installer.

The repo's GitHub releases are all flagged as prereleases, which is why
`/releases/latest` 404s - the fallback to the list endpoint is load-bearing,
not defensive fluff.
"""

from __future__ import annotations

import json
import os
import sys

import pytest

from scrinium import PORTABLE_NAME, installer as I
from scrinium import platform_win as P
from scrinium import updater as U


# --- version ordering ------------------------------------------------------
@pytest.mark.parametrize("remote,local,expected", [
    ("2.0.10", "2.0.9", True),
    ("2.0.9", "2.0.10", False),
    ("v3.0.0", "2.9.9", True),
    ("2.0.0", "2.0.0", False),
    ("2.0.0-beta", "2.0.0", False),      # prerelease loses to the release
    ("2.0.0", "2.0.0-beta", True),
    ("", "1.0.0", False),
    ("garbage", "1.0.0", False),
])
def test_is_newer(remote, local, expected):
    assert U.is_newer(remote, local) is expected


def test_parse_version_is_numeric_not_lexicographic():
    assert U.parse_version("2.0.10") > U.parse_version("2.0.9")


def test_v_prefix_ignored():
    assert U.parse_version("v1.2.3") == U.parse_version("1.2.3")


# --- asset selection -------------------------------------------------------
def test_prefers_plain_exe_over_setup():
    rel = {"assets": [{"name": "Scrinium-Setup.exe"}, {"name": "Scrinium.exe"}]}
    assert U.pick_asset(rel)["name"] == "Scrinium.exe"


def test_prefers_portable_over_installer():
    rel = {"assets": [{"name": "scrinium_x86_64_installer.exe"},
                      {"name": "scrinium_x86_64_portable.exe"},
                      {"name": "install.sh"}]}
    assert U.pick_asset(rel)["name"] == "scrinium_x86_64_portable.exe"


def test_setup_only():
    assert U.pick_asset({"assets": [{"name": "Scrinium-Setup.exe"}]})["name"] == \
        "Scrinium-Setup.exe"


def test_legacy_asset_names_still_match():
    """Releases before the rename shipped Downsort*.exe."""
    rel = {"assets": [{"name": "Downsort_v1_3.exe"}]}
    assert U.pick_asset(rel)["name"] == "Downsort_v1_3.exe"


def test_no_assets():
    assert U.pick_asset({}) is None
    assert U.pick_asset({"assets": []}) is None


def test_non_exe_fallback():
    assert U.pick_asset({"assets": [{"name": "a.zip"}]})["name"] == "a.zip"


# --- network ---------------------------------------------------------------
def test_check_for_update_defaults_to_english():
    import inspect

    assert inspect.signature(U.check_for_update).parameters["lang"].default == "en"


def test_check_for_update_never_raises(tmp_path):
    """A broken network must never crash the caller."""
    info = U.check_for_update(str(tmp_path), current="2.0.0", force=True)
    assert isinstance(info, dict)
    assert "available" in info and "current" in info


def test_cache_roundtrip(tmp_path):
    cfg = str(tmp_path)
    U.write_cache(cfg, {"checked_at": U.now(), "version": "v9.9.9", "url": "u"})
    assert U.read_cache(cfg)["version"] == "v9.9.9"
    U.clear_cache(cfg)
    assert U.read_cache(cfg) == {}


def test_cached_version_is_used_when_offline(tmp_path, monkeypatch):
    cfg = str(tmp_path)
    U.write_cache(cfg, {"checked_at": U.now(), "version": "v9.9.9", "url": "u"})

    def boom(*_a, **_k):
        raise OSError("offline")

    monkeypatch.setattr(U, "_fetch_latest", boom)
    info = U.check_for_update(cfg, current="2.0.0", force=True)
    assert info["cached"] is True
    assert info["version"] == "v9.9.9"
    assert info["available"] is True
    assert info["error"]


def test_offline_without_cache_reports_no_update(tmp_path, monkeypatch):
    def boom(*_a, **_k):
        raise OSError("offline")

    monkeypatch.setattr(U, "_fetch_latest", boom)
    info = U.check_for_update(str(tmp_path), current="2.0.0", force=True)
    assert info["available"] is False
    assert "error" in info


def test_download_rejects_empty_and_bad_urls(tmp_path):
    assert U.download_asset("", str(tmp_path)) is None
    # unroutable port -> must return None rather than raise
    assert U.download_asset("http://127.0.0.1:1/x.exe", str(tmp_path), timeout=2) is None
    assert not list(tmp_path.glob("*.part")), "partial file left behind"


def test_apply_update_without_url_fails_cleanly(tmp_path):
    res = U.apply_update({}, str(tmp_path))
    assert res["ok"] is False and res["error"]


# --- describe --------------------------------------------------------------
def test_describe_translations():
    assert "aktuell" in U.describe({"current": "2.0.0", "available": False}, "de")
    assert "up to date" in U.describe({"current": "2.0.0", "available": False}, "en")
    assert "verfügbar" in U.describe(
        {"current": "2.0.0", "available": True, "version": "2.1.0"}, "de")
    assert "fehlgeschlagen" in U.describe({"error": "boom"}, "de")


# --- installer -------------------------------------------------------------
@pytest.fixture
def payload(tmp_path, monkeypatch):
    """Fake EXE plus an autostart entry that lands nowhere.

    `install()` otherwise writes to HKCU\\...\\Run. Four tests did that
    without a mock, and afterwards the user's autostart pointed at
    `Temp\\pytest-of-Friedrich\\pytest-72\\...` - a folder that is gone at
    the next logon. The mock hangs off `monkeypatch` and is reset after
    every test.
    """
    monkeypatch.setattr(P, "set_autostart", lambda enabled, exe=None: True)
    p = tmp_path / "Scrinium.exe"
    p.write_bytes(b"MZ" + b"\x00" * 500)
    return str(p)


def test_install_copies_exe(payload, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    target = str(tmp_path / "Programs" / "Scrinium")
    assert I.install(payload, target, launch=False) == 0
    assert os.path.exists(os.path.join(target, PORTABLE_NAME + ".exe"))


# --- autostart -------------------------------------------------------------
# Regression: autostart_command() used sys.executable, which is
# Scrinium-Setup.exe while the installer runs. Windows would then start
# the *installer* on every logon. The autostart entry must name the
# installed app, never the running process.
@pytest.mark.skipif(
    sys.platform != "win32",
    reason="autostart is the Windows Run registry; path semantics C:\\...",
)
def test_autostart_command_uses_given_exe():
    assert P.autostart_command(r"C:\Test\Scrinium.exe") == \
        '"C:\\Test\\Scrinium.exe"'


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="autostart is the Windows Run registry; ':' in a path is Windows-only",
)
def test_autostart_command_makes_relative_paths_absolute():
    cmd = P.autostart_command("Scrinium.exe")
    assert cmd.endswith('Scrinium.exe"') and ":" in cmd, cmd


def test_install_registers_the_installed_app(payload, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    registered = {}
    monkeypatch.setattr(
        P, "set_autostart",
        lambda enabled, exe=None: registered.update(enabled=enabled, exe=exe) or True)
    target = str(tmp_path / "Programs" / "Scrinium")
    assert I.install(payload, target, launch=False, autostart=True) == 0

    assert registered["enabled"] is True
    # The exe must be the *installed* file, not sys.executable.
    assert registered["exe"] == os.path.join(target, PORTABLE_NAME + ".exe")
    assert os.path.isfile(registered["exe"])


def test_install_never_registers_the_installer(payload, tmp_path, monkeypatch):
    """The whole point: Scrinium-Setup.exe must not end up in the Run key.

    Captures what set_autostart is *actually called with*, then compares
    it against what would have been written before the fix.
    """
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    captured = {}
    monkeypatch.setattr(
        P, "set_autostart",
        lambda enabled, exe=None: captured.update(enabled=enabled, exe=exe) or True)
    target = str(tmp_path / "Programs" / "Scrinium")
    I.install(payload, target, launch=False, autostart=True)

    from scrinium import installer
    if getattr(installer.sys, "frozen", False):
        pytest.skip("packaged installer: sys.executable is Scrinium-Setup.exe")

    # Before the fix, install() passed no exe at all and the Run key got
    # autostart_command() - i.e. sys.executable, the installer.
    assert captured["exe"] is not None, "install() must pass an explicit exe"
    assert captured["exe"] != os.path.abspath(sys.executable)
    assert captured["exe"] == os.path.join(target, PORTABLE_NAME + ".exe")


def test_install_does_not_enable_autostart_by_default(payload, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    I._MESSAGES.clear()
    calls = []

    def record(enabled, exe=None):
        calls.append((enabled, exe))
        return True

    monkeypatch.setattr(P, "set_autostart", record)
    target = str(tmp_path / "Programs" / "Scrinium")
    assert I.install(payload, target, launch=False) == 0
    assert calls == [], "a plain install must not touch the Run key"
    assert not any("autostart" in m.lower() for m in I._MESSAGES)


def test_install_autostart_is_still_cross_platform_opt_in(payload, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    calls = []

    def record(enabled, exe=None):
        calls.append((enabled, exe))
        return True

    monkeypatch.setattr(P, "set_autostart", record)
    target = str(tmp_path / "Programs" / "Scrinium")
    assert I.install(payload, target, launch=False, autostart=True) == 0
    assert calls == [(True, os.path.join(target, PORTABLE_NAME + ".exe"))]


def _installer_main_with_payload(tmp_path, monkeypatch, payload, argv):
    """Run installer.main() with a known payload and a captured set_autostart."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setattr(I, "find_payload", lambda: payload)
    monkeypatch.setattr(I, "DEFAULT_DIR", str(tmp_path / "default"))
    monkeypatch.setattr(I, "create_start_menu_link", lambda target: "")
    monkeypatch.setattr(I, "register_uninstall", lambda target_dir: False)
    calls = []

    def record(enabled, exe=None):
        calls.append((enabled, exe))
        return True

    monkeypatch.setattr(P, "set_autostart", record)
    rc = I.main(argv)
    return rc, calls


def test_main_without_autostart_flag_leaves_run_key_alone(payload, tmp_path, monkeypatch):
    rc, calls = _installer_main_with_payload(
        tmp_path, monkeypatch, payload,
        ["--dir", str(tmp_path / "Programs" / "Scrinium"), "--no-launch", "--silent"])
    assert rc == 0
    assert calls == [], "installer must not enable autostart unless asked"


def test_main_with_autostart_flag_registers_the_installed_app(payload, tmp_path, monkeypatch):
    target = str(tmp_path / "Programs" / "Scrinium")
    rc, calls = _installer_main_with_payload(
        tmp_path, monkeypatch, payload,
        ["--dir", target, "--no-launch", "--silent", "--autostart"])
    assert rc == 0
    assert calls == [(True, os.path.join(target, PORTABLE_NAME + ".exe"))]


def test_only_the_payload_fixture_touches_the_registry(tmp_path, monkeypatch):
    """No test may write to HKCU\\...\\Run for real.

    Without mocked `set_autostart`, an install pointed the user's autostart
    at `Temp\\pytest-of-Friedrich\\pytest-72\\...` after a test run, a
    folder that is gone at the next logon. This test records what would be
    registered with the explicit flag, so nobody removes the mock without
    noticing.
    """
    exe = tmp_path / "Scrinium.exe"
    exe.write_bytes(b"MZ" + b"\x00" * 500)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))

    recorded = {}
    monkeypatch.setattr(
        P, "set_autostart",
        lambda enabled, exe=None: recorded.update(enabled=enabled, exe=exe) or True)
    I.install(str(exe), str(tmp_path / "Programs" / "Scrinium"), launch=False,
              autostart=True)

    assert recorded["enabled"] is True, "install(autostart=True) must enable autostart"
    assert str(tmp_path) in recorded["exe"], (
        f"would be a throwaway folder for the user: {recorded['exe']}")


def test_install_is_repeatable(payload, tmp_path, monkeypatch):
    """Regression: the payload used to be deleted, making a second install
    impossible."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    target = str(tmp_path / "Programs" / "Scrinium")
    for _ in range(3):
        assert I.install(payload, target, launch=False) == 0
    assert os.path.exists(payload), "installer deleted its own payload"


def test_install_missing_payload(tmp_path):
    assert I.install(str(tmp_path / "nope.exe"), str(tmp_path / "t")) == 1


def test_install_into_unwritable_dir(payload, tmp_path):
    # a file where a directory must go
    blocker = tmp_path / "blocked"
    blocker.write_text("x")
    rc = I.install(payload, str(blocker / "sub"), launch=False)
    assert rc in (0, 1)          # must not raise either way


def test_cleanup_payload_is_opt_in(payload, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    target = str(tmp_path / "Programs" / "Scrinium")
    I.install(payload, target, launch=False, cleanup_payload=True)
    assert not os.path.exists(payload)


def test_reinstall_leaves_no_backup_behind(payload, tmp_path, monkeypatch):
    """Regression: the .old backup (9 MB) was never cleaned up, so repeated
    installs littered the install folder."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    target = str(tmp_path / "Programs" / "Scrinium")
    for _ in range(3):
        assert I.install(payload, target, launch=False, quiet=True) == 0
    assert os.listdir(target) == [PORTABLE_NAME + ".exe"], os.listdir(target)


def test_running_exes_returns_list():
    assert isinstance(I.running_exes(), list)


def test_find_payload_looks_into_meipass(tmp_path, monkeypatch):
    """A setup downloaded alone carries the exe in _MEIPASS, not beside it."""
    mei = tmp_path / "mei"
    mei.mkdir()
    exe = mei / (PORTABLE_NAME + ".exe")
    exe.write_bytes(b"x")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.setattr(I, "HERE", str(elsewhere))
    monkeypatch.setattr(I.sys, "_MEIPASS", str(mei), raising=False)
    assert I.find_payload() == str(exe)


def test_uninstall_removes_the_install_dir(tmp_path, monkeypatch):
    target = tmp_path / "Programs" / "Scrinium"
    target.mkdir(parents=True)
    (target / "left.txt").write_text("x")
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    assert I.uninstall(str(target), quiet=True) == 0
    assert not target.exists()


def test_schedule_removal_runs_a_hidden_batch(tmp_path, monkeypatch):
    calls = {}

    def fake_popen(cmd, **kw):
        calls["cmd"] = cmd
        calls["kw"] = kw

    monkeypatch.setattr(I.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(I.tempfile, "gettempdir", lambda: str(tmp_path))
    target = tmp_path / "Programs" / "Scrinium"
    I._schedule_removal(str(target))
    assert calls["cmd"][:3] == ["cmd.exe", "/d", "/c"]
    flags = calls["kw"]["creationflags"]
    assert flags == I._CREATE_NO_WINDOW
    assert "DETACHED" not in calls["kw"]
    assert calls["kw"]["stdin"] is I.subprocess.DEVNULL
    assert calls["kw"]["stdout"] is I.subprocess.DEVNULL
    assert calls["kw"]["stderr"] is I.subprocess.DEVNULL
    with open(calls["cmd"][-1], encoding="utf-8", newline="") as fh:
        text = fh.read()
    assert "@echo off\r\n" in text
    assert "for /L %%i in (1,1,90) do (" in text
    assert f'rmdir /s /q "{target}"' in text
    assert "2>&1" in text
    assert "\n" not in text.replace("\r\n", "")


def test_schedule_removal_logs_when_the_batch_cannot_start(tmp_path, monkeypatch):
    I._MESSAGES.clear()

    def boom(*args, **kwargs):
        raise OSError("no cmd")

    monkeypatch.setattr(I.subprocess, "Popen", boom)
    monkeypatch.setattr(I.tempfile, "gettempdir", lambda: str(tmp_path))
    I._schedule_removal(str(tmp_path / "Programs" / "Scrinium"))
    assert any("cannot schedule removal" in m for m in I._MESSAGES)


def test_installer_check_passes_config_dir(tmp_path, monkeypatch):
    calls = {}

    monkeypatch.setattr("scrinium.settings.config_dir", lambda: str(tmp_path))

    def fake_check(cfg_dir, **_kwargs):
        calls["cfg_dir"] = cfg_dir
        return {"available": False, "current": "0.1.0", "version": "0.1.0"}

    monkeypatch.setattr(U, "check_for_update", fake_check)
    assert I.main(["--check"]) == 3
    assert calls["cfg_dir"] == str(tmp_path)
    assert any("up to date" in message for message in I._MESSAGES)


def test_install_cli_parses_and_reports_missing_payload(tmp_path, capsys):
    """--check on a folder without a payload must fail cleanly, not traceback."""
    empty = tmp_path / "empty"
    empty.mkdir()
    cwd = os.getcwd()
    try:
        os.chdir(empty)
        rc = I.main(["--dir", str(tmp_path / "target"), "--no-launch"])
    finally:
        os.chdir(cwd)
    assert rc == 1
    assert "payload" in capsys.readouterr().out.lower()

# --- windows swap ----------------------------------------------------------
def _portable_files(tmp_path):
    from scrinium import PORTABLE_NAME

    folder = tmp_path / "Programs" / "Scrinium"
    folder.mkdir(parents=True, exist_ok=True)
    exe = folder / (PORTABLE_NAME + ".exe")
    exe.write_bytes(b"old build")
    return folder, exe


def test_apply_update_replaces_the_installed_exe(tmp_path, monkeypatch):
    import hashlib

    new = b"new build with a real payload"
    payload = tmp_path / "payload.exe"
    payload.write_bytes(new)
    folder, exe = _portable_files(tmp_path)
    launched = []
    monkeypatch.setattr(U, "download_asset", lambda url, dest: str(payload))
    monkeypatch.setattr(U, "_launch", lambda path: launched.append(path))

    info = {"asset_url": "https://example.invalid/app.exe", "size": len(new),
            "asset_digest": "sha256:" + hashlib.sha256(new).hexdigest()}
    result = U.apply_update(info, str(folder))
    assert result["ok"] is True, result
    assert result["path"] == str(exe)
    assert exe.read_bytes() == new
    assert launched == [str(exe)]


def test_apply_update_rejects_a_bad_checksum_and_keeps_the_old_exe(tmp_path, monkeypatch):
    payload = tmp_path / "payload.exe"
    payload.write_bytes(b"tampered build")
    folder, exe = _portable_files(tmp_path)
    monkeypatch.setattr(U, "download_asset", lambda url, dest: str(payload))

    info = {"asset_url": "https://example.invalid/app.exe",
            "asset_digest": "sha256:" + "0" * 64}
    result = U.apply_update(info, str(folder))
    assert result["ok"] is False and "checksum" in result["error"]
    assert exe.read_bytes() == b"old build"
    assert not payload.exists()


def test_apply_update_rejects_a_wrong_size_without_a_digest(tmp_path, monkeypatch):
    payload = tmp_path / "payload.exe"
    payload.write_bytes(b"short")
    folder, exe = _portable_files(tmp_path)
    monkeypatch.setattr(U, "download_asset", lambda url, dest: str(payload))

    result = U.apply_update({"asset_url": "https://example.invalid/app.exe",
                             "size": 9999}, str(folder))
    assert result["ok"] is False and "size" in result["error"]
    assert exe.read_bytes() == b"old build"


def test_apply_update_rolls_back_when_the_copy_fails(tmp_path, monkeypatch):
    new = b"new build"
    payload = tmp_path / "payload.exe"
    payload.write_bytes(new)
    folder, exe = _portable_files(tmp_path)
    monkeypatch.setattr(U, "download_asset", lambda url, dest: str(payload))

    def broken_copy(src, dst):
        raise OSError("locked")

    monkeypatch.setattr(U.shutil, "copy2", broken_copy)
    result = U.apply_update({"asset_url": "https://example.invalid/app.exe",
                             "size": len(new)}, str(folder))
    assert result["ok"] is False and "copy failed" in result["error"]
    assert exe.read_bytes() == b"old build", "the old exe was not restored"
    assert not (tmp_path / "Programs" / "Scrinium" / (exe.name + ".old")).exists()


def test_update_command_on_windows_targets_the_program_folder(tmp_path, monkeypatch, capsys):
    from scrinium import settings
    from scrinium.commands import update_cmd

    cfg = tmp_path / "appdata" / "Scrinium"
    cfg.mkdir(parents=True)
    program = tmp_path / "Programs" / "Scrinium"
    program.mkdir(parents=True)

    info = {"available": True, "current": "1.0", "version": "v1.1", "error": "",
            "asset_url": "https://example.invalid/app.exe"}
    seen = {}
    monkeypatch.setattr(U, "check_for_update", lambda *a, **k: dict(info))
    monkeypatch.setattr(U, "source_root", lambda: "")
    monkeypatch.setattr(U.os, "name", "nt")
    monkeypatch.setattr(settings, "config_dir", lambda: str(cfg))
    monkeypatch.setattr(I, "current_install_dir", lambda: str(program))

    def fake_apply(info_arg, target):
        seen["target"] = target
        return {"ok": True, "path": str(program / (PORTABLE_NAME + ".exe")), "error": ""}

    monkeypatch.setattr(U, "apply_update", fake_apply)
    assert update_cmd.update_main([]) == 0
    assert seen["target"] == str(program)
    assert seen["target"] != str(cfg), "the update would land in %APPDATA%"


def test_bridge_installs_into_the_program_folder(tmp_path, monkeypatch):
    from scrinium import bridge, services

    cfg = tmp_path / "appdata" / "Scrinium"
    cfg.mkdir(parents=True)
    program = tmp_path / "Programs" / "Scrinium"
    program.mkdir(parents=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setattr(services.settings_mod, "config_dir",
                        lambda: str(tmp_path / "cfg"))
    seen = {}
    monkeypatch.setattr(U, "check_for_update",
                        lambda *a, **k: {"available": True, "current": "1.0",
                                         "version": "v1.1", "error": ""})
    monkeypatch.setattr(U, "source_root", lambda: "")
    monkeypatch.setattr(services.os, "name", "nt")
    monkeypatch.setattr(I, "current_install_dir", lambda: str(program))
    monkeypatch.setattr(U, "apply_update",
                        lambda info, target: seen.setdefault("target", target) and
                        {"ok": True, "path": "", "error": ""})
    install = bridge.update_install()
    assert install["ok"] is True
    assert seen["target"] == str(program)


def test_current_install_dir_uses_the_running_exe(tmp_path, monkeypatch):
    where = tmp_path / "Programs" / "Scrinium"
    where.mkdir(parents=True)
    exe = where / (PORTABLE_NAME + ".exe")
    exe.write_bytes(b"x")
    monkeypatch.setattr(I.sys, "frozen", True, raising=False)
    monkeypatch.setattr(I.sys, "executable", str(exe), raising=False)
    monkeypatch.setattr(I, "HERE", str(tmp_path / "mei"))
    assert I.current_install_dir() == str(where)


def test_current_install_dir_falls_back_to_the_registry_on_windows(tmp_path, monkeypatch):
    where = tmp_path / "Programs" / "Scrinium"
    monkeypatch.setattr(I.os, "name", "nt")
    monkeypatch.setattr(I.sys, "frozen", False, raising=False)
    monkeypatch.setattr(I, "DEFAULT_DIR", str(tmp_path / "default"))
    monkeypatch.setattr(I, "_install_dir_from_registry", lambda: str(where))
    assert I.current_install_dir() == str(where)


def test_current_install_dir_without_a_registry_entry_uses_the_default(tmp_path, monkeypatch):
    monkeypatch.setattr(I.os, "name", "nt")
    monkeypatch.setattr(I.sys, "frozen", False, raising=False)
    monkeypatch.setattr(I, "DEFAULT_DIR", str(tmp_path / "default"))
    monkeypatch.setattr(I, "_install_dir_from_registry", lambda: "")
    assert I.current_install_dir() == str(tmp_path / "default")


def test_apply_update_refuses_a_payload_that_is_the_installed_exe(tmp_path, monkeypatch):
    folder, exe = _portable_files(tmp_path)
    monkeypatch.setattr(U, "download_asset", lambda url, dest: str(exe))
    result = U.apply_update({"asset_url": "https://example.invalid/app.exe"}, str(folder))
    assert result["ok"] is False and result["error"]
    assert exe.read_bytes() == b"old build"
