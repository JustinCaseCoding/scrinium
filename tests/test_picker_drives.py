"""Windows drive switching: the picker receives the drive roots from browse()."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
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


NODE = shutil.which("node") or shutil.which("nodejs")
DRIVE_HARNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "picker_drives_harness.js")


@pytest.fixture(scope="module")
def drive_picker():
    if not NODE:
        pytest.skip("node is not installed")
    proc = subprocess.run([NODE, DRIVE_HARNESS], capture_output=True, text=True,
                          timeout=30)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_the_drive_rows_sit_at_the_top_and_open_the_root(drive_picker):
    flow = drive_picker["drive"]
    assert flow["firstRows"] == "C:\\,D:\\"
    assert flow["driveRows"] == 2
    assert flow["upEnabledOnHome"] is True
    assert flow["afterDriveClick"] == "browse:,browse:D:\\"
    assert flow["dPath"] == "D:\\"
    assert flow["dFileNames"] == "C:\\,D:\\,from-d.tool"
    assert flow["fileSelected"] == "true"
    assert flow["installEnabled"] is True


def test_up_on_a_drive_root_lists_the_drives_again(drive_picker):
    """C:\\ has no parent, so Up falls back to the synthetic drive list."""
    flow = drive_picker["rootUp"]
    assert flow["atDriveRoot"] == "browse:"
    assert flow["upAtDriveRootEnabled"] is True
    assert flow["emptyRows"] == "C:\\,D:\\"
    assert flow["upClickBrowse"] == ""
    assert flow["listAfterUp"] == "C:\\,D:\\"
    assert flow["driveRowCountAfterUp"] == 2
    assert flow["upDisabledOnDriveList"] is True
    assert flow["pathAfterUp"] == ""
    assert flow["noteAfterUp"] == "DR"
    assert flow["installDisabledOnDriveList"] is True
