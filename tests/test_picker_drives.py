"""Windows drive switching: the picker receives the drive roots from browse()."""

from __future__ import annotations

import types

import pytest

from scrinium import bridge


class FakeKernel32:
    def __init__(self, mask):
        self.mask = mask
        self.roots = []

    def GetLogicalDrives(self):
        return self.mask

    def GetDriveTypeW(self, root):
        self.roots.append(root)
        return 3


def fake_windll(monkeypatch, mask):
    kernel = FakeKernel32(mask)
    monkeypatch.setitem(bridge.__dict__, "ctypes", types.SimpleNamespace(
        windll=types.SimpleNamespace(kernel32=kernel)))
    return kernel


def test_windows_reports_every_drive_as_its_root(monkeypatch):
    kernel = fake_windll(monkeypatch, 0b1011)
    assert bridge._windows_drives() == ["A:\\", "B:\\", "D:\\"]
    assert kernel.roots == ["A:\\", "B:\\", "D:\\"]


def test_a_windows_drive_list_falls_back_to_empty_without_the_api(monkeypatch):
    def boom():
        raise OSError("no windll")

    monkeypatch.setitem(bridge.__dict__, "ctypes", types.SimpleNamespace(
        windll=types.SimpleNamespace(
            kernel32=types.SimpleNamespace(GetLogicalDrives=boom))))
    assert bridge._windows_drives() == []


def test_browse_returns_the_drives_only_on_windows(monkeypatch, tmp_path):
    fake_windll(monkeypatch, 0b1011)
    (tmp_path / "pkg.tool").write_bytes(b"x")
    monkeypatch.setattr(bridge.os, "name", "nt")
    result = bridge.browse(str(tmp_path))
    assert result["ok"] is True
    assert result["drives"] == ["A:\\", "B:\\", "D:\\"]
    assert result["parent"] == str(tmp_path.parent)
    assert [row["name"] for row in result["entries"]] == ["pkg.tool"]

    monkeypatch.setattr(bridge.os, "name", "posix")
    assert bridge.browse(str(tmp_path))["drives"] == []


def test_browse_keeps_the_drives_when_the_folder_is_unreadable(monkeypatch, tmp_path):
    fake_windll(monkeypatch, 0b0101)
    monkeypatch.setattr(bridge.os, "name", "nt")
    result = bridge.browse(str(tmp_path / "missing"))
    assert result["drives"] == ["A:\\", "C:\\"]
