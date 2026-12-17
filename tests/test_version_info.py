"""The windows version resource: four numbers from the version, suffix in text."""

from __future__ import annotations

import os

import pytest

from scrinium import VERSION, version_info


def _compile(source: str):
    names = ("VSVersionInfo", "FixedFileInfo", "StringFileInfo",
             "StringTable", "StringStruct", "VarFileInfo", "VarStruct")
    scope = {name: (lambda n: lambda *a, **k: (n, a, k))(name) for name in names}
    exec(source, scope)
    return scope


def test_numbers_drop_the_suffix():
    assert version_info.numbers("0.1.0-alpha.2") == (0, 1, 0, 0)
    assert version_info.numbers("1.2.3") == (1, 2, 3, 0)
    assert version_info.numbers("1.2.3.4") == (1, 2, 3, 4)


def test_numbers_refuse_a_fifth_part():
    with pytest.raises(ValueError):
        version_info.numbers("1.2.3.4.5")


def test_text_is_python_and_carries_the_version():
    source = version_info.text(VERSION)
    _compile(source)
    assert f"filevers={version_info.numbers(VERSION)}" in source
    assert f"('FileVersion', '{VERSION}')" in source
    assert f"('ProductVersion', '{VERSION}')" in source
    assert "('OriginalFilename', 'scrinium_x86_64_portable.exe')" in source


def test_text_takes_another_exe_name():
    source = version_info.text("0.1.0-alpha.2", "scrinium_x86_64_installer.exe")
    assert "('OriginalFilename', 'scrinium_x86_64_installer.exe')" in source


def test_write_creates_the_folder_and_returns_the_path(tmp_path):
    target = str(tmp_path / "build" / "version_info.txt")
    assert version_info.write(target) == target
    assert os.path.isfile(target)
    assert VERSION in open(target, encoding="utf-8").read()


def test_both_specs_use_the_generator():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in ("Scrinium.spec", "Installer.spec"):
        source = open(os.path.join(root, name), encoding="utf-8").read()
        assert "from scrinium.version_info import write" in source
        assert "version=" in source
