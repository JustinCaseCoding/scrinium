"""CLI end-to-end via subprocess, plus i18n and util helpers."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import types

import pytest

from scrinium import i18n, util

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SANDBOX = None


def test_cli_texts_come_from_the_language_tables():
    en, de = i18n.STRINGS["en"], i18n.STRINGS["de"]
    assert en["console.run_dry_head"] == "Dry run - nothing is changed"
    assert en["console.run_head"] == "Run"
    assert en["console.install_first"] == \
        "install it first: scrinium catalog install {id}"
    assert en["console.tool_commands"] == "commands: {names}"
    assert de["console.run_dry_head"] != en["console.run_dry_head"]
    assert de["console.run_head"] != en["console.run_head"]
    assert de["console.install_first"] != en["console.install_first"]
    assert de["console.tool_commands"] != en["console.tool_commands"]


@pytest.fixture(autouse=True)
def isolated_config(tmp_path_factory):
    """Point the config dir at a throwaway folder.

    run_cli() copies os.environ per call, so the override has to live in the
    real process environment - monkeypatch.setenv would not reach the
    subprocess. Without this the tests read and write the *real* user config.
    """
    global _SANDBOX
    sandbox = tmp_path_factory.mktemp("config")
    _SANDBOX = str(sandbox)
    return _SANDBOX


def run_cli(*args, cwd=None):
    env = dict(os.environ, PYTHONPATH=REPO, XDG_CONFIG_HOME=_SANDBOX)
    return subprocess.run(
        [sys.executable, "-m", "scrinium", *args],
        capture_output=True, text=True, cwd=cwd or REPO, env=env, timeout=120,
    )


def test_version():
    r = run_cli("--version")
    assert r.returncode == 0 and "Scrinium" in r.stdout


def test_help_lists_commands():
    r = run_cli("help")
    assert r.returncode == 0
    for name in ("--json", "update", "help", "catalog", "settings"):
        assert name in r.stdout


def test_help_takes_one_command():
    r = run_cli("help", "update")
    assert r.returncode == 0
    assert "update check" in r.stdout and "run [dry]" not in r.stdout
    assert run_cli("help", "bogus").returncode == 2


def test_old_flags_are_gone():
    for flag in ("--help", "-h", "--lang", "--check-update"):
        assert run_cli(flag).returncode == 2


def test_bare_call_prints_help():
    r = run_cli()
    assert r.returncode == 0 and "run [dry]" in r.stdout


def test_settings_lang_switches_this_output():
    r = run_cli("settings", "lang", "de")
    assert r.returncode == 0 and "EINSTELLUNG" in r.stdout
    assert "KOMMANDO" in run_cli("help").stdout


def test_core_module_lists_tools_without_a_name_error():
    env = dict(os.environ, PYTHONPATH=REPO, XDG_CONFIG_HOME=_SANDBOX)
    r = subprocess.run([sys.executable, "-m", "scrinium.core"],
                       capture_output=True, text=True, cwd=REPO, env=env,
                       timeout=120)
    assert r.returncode == 0, r.stderr
    assert "Tools in" in r.stdout
    assert "(none)" in r.stdout


def test_commands_are_listed():
    r = run_cli("commands")
    assert r.returncode == 0
    for name in ("run", "settings", "catalog", "tool", "path"):
        assert name in r.stdout


def test_settings_json():
    r = run_cli("settings", "--json")
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["language"] in ("de", "en")
    assert data["theme"] in ("system", "dark", "light")


def test_settings_writes_config():
    r = run_cli("settings", "language=de")
    assert r.returncode == 0, r.stderr
    path = os.path.join(_SANDBOX, "scrinium", "config.json")
    with open(path, encoding="utf-8") as fh:
        assert json.load(fh)["language"] == "de"


def test_settings_rejects_unknown_key():
    assert run_cli("settings", "nonsense=1").returncode == 2


def test_path_prints_the_config_file():
    r = run_cli("path")
    assert r.returncode == 0
    assert r.stdout.strip().endswith("config.json")


def test_run_unknown_tool_returns_2():
    r = run_cli("run", "no_such_tool")
    assert r.returncode == 2


def test_tools_list_is_json():
    r = run_cli("tools", "list", "--json")
    assert r.returncode == 0
    assert isinstance(json.loads(r.stdout), list)


# --- i18n ------------------------------------------------------------------
def test_language_tables_have_same_keys():
    de, en = set(i18n.STRINGS["de"]), set(i18n.STRINGS["en"])
    assert de == en
    assert len(de) > 80


def test_translator_interpolates():
    t = i18n.T("en")
    assert t("console.not_installed", id="demo") == "not installed: demo"


def test_translator_falls_back_to_key():
    assert i18n.T("en")("no_such_key") == "no_such_key"


def test_translator_survives_bad_format_args():
    text = i18n.T("en")("console.not_installed")
    assert "{id}" in text


def test_set_lang_switches_global():
    i18n.set_lang("en")
    assert i18n.get_lang() == "en"
    i18n.set_lang("de")
    assert i18n.get_lang() == "de"


# --- console encoding ------------------------------------------------------
def _stream(encoding: str):
    return types.SimpleNamespace(encoding=encoding)


def test_ascii_safe_keeps_text_on_a_utf8_stream():
    from scrinium import cli

    text = "Größe 3,5 – Datei… ✓"
    safe = cli._ascii_safe(text, _stream("utf-8"))
    assert "Größe" in safe
    assert "?" not in safe
    assert safe == "Größe 3,5 - Datei... OK"


def test_ascii_safe_falls_back_for_a_narrow_stream():
    from scrinium import cli

    safe = cli._ascii_safe("Größe", _stream("ascii"))
    assert safe == "Gr??e"
    narrow = cli._ascii_safe("Größe", _stream("cp1251"))
    assert "?" in narrow
    assert cli._ascii_safe("Größe", None) == "Größe"


def test_ascii_safe_keeps_symbols_a_cp1252_stream_carries():
    from scrinium import cli

    safe = cli._ascii_safe("Größe €", _stream("cp1252"))
    assert safe == "Größe €"


def test_cli_prints_umlauts_unchanged():
    r = run_cli("settings", "language", "de")
    assert r.returncode == 0
    assert "EINSTELLUNG" in r.stdout
    assert "Einstellungsdatei" in r.stdout or "Datei" in r.stdout
    assert "?" not in r.stdout
    r = run_cli("settings")
    assert "Datei" in r.stdout, r.stdout
    assert "?" not in r.stdout


# --- util ------------------------------------------------------------------
@pytest.mark.parametrize("size,expected", [
    (0, "0 B"), (512, "512 B"), (1024, "1.0 KB"), (1536, "1.5 KB"),
    (1024 ** 2, "1.0 MB"), (1024 ** 3, "1.0 GB"), (1024 ** 4, "1.0 TB"),
])
def test_human_size(size, expected):
    assert util.human_size(size) == expected


def test_human_size_bad_input():
    assert util.human_size("nope") == "?"


def test_atomic_write_replaces(tmp_path):
    target = tmp_path / "x.json"
    util.atomic_write(str(target), '{"a": 1}')
    util.atomic_write(str(target), '{"a": 2}')
    assert target.read_text(encoding="utf-8") == '{"a": 2}'
    assert not list(tmp_path.glob(".tmp_*"))


def test_is_inside_and_same_path(tmp_path):
    child = tmp_path / "a" / "b"
    child.mkdir(parents=True)
    assert util.is_inside(str(child), str(tmp_path))
    assert util.is_inside(str(tmp_path), str(tmp_path))
    assert not util.is_inside(str(tmp_path), str(child))
    assert util.same_path(str(child), str(child))


def test_norm_path_strips_trailing_slash():
    assert util.norm_path("C:/Users/x/") == "C:/Users/x"
    assert util.norm_path("C:\\Users\\x") == "C:/Users/x"
    assert util.norm_path("") == ""


def test_unknown_command_points_at_the_command_list():
    result = run_cli("list")
    assert result.returncode == 2
    assert "unknown command: list" in result.stderr + result.stdout
    assert "scrinium commands" in result.stderr + result.stdout
