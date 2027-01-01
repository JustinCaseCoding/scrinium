

def test_the_updater_asks_the_living_repository():
    from scrinium import updater
    assert "JustinCase-306" not in updater.API_LIST
    assert "/JustinCaseCoding/scrinium/" in updater.API_LIST


def test_the_updater_sees_a_pre_release(monkeypatch):
    from scrinium import updater

    releases = [{"tag_name": "v0.1.0-alpha.1", "prerelease": True,
                 "draft": False, "assets": []},
                {"tag_name": "v0.0.3-beta.1", "prerelease": False,
                 "draft": False, "assets": []}]
    monkeypatch.setattr(updater, "_get_json", lambda url: releases)
    assert updater._fetch_latest()["tag_name"] == "v0.1.0-alpha.1"


def test_a_draft_is_never_the_newest(monkeypatch):
    from scrinium import updater

    releases = [{"tag_name": "v9.9.9", "draft": True, "assets": []},
                {"tag_name": "v0.1.0-alpha.1", "draft": False, "assets": []}]
    monkeypatch.setattr(updater, "_get_json", lambda url: releases)
    assert updater._fetch_latest()["tag_name"] == "v0.1.0-alpha.1"


def test_update_check_carries_the_wheel_url(tmp_path, monkeypatch):
    from scrinium import updater

    release = {
        "tag_name": "v9.9.9", "html_url": "https://example.invalid/release",
        "body": "", "published_at": "",
        "assets": [
            {"name": "scrinium_x86_64_portable.exe", "size": 10,
             "browser_download_url": "https://example.invalid/portable.exe"},
            {"name": "scrinium-9.9.9-py3-none-any.whl", "size": 20,
             "browser_download_url": "https://example.invalid/wheel.whl"},
        ],
    }
    monkeypatch.setattr(updater, "_fetch_latest", lambda: release)
    info = updater.check_for_update(str(tmp_path), current="0.0.1", force=True)
    assert info["asset_url"].endswith("portable.exe")
    assert info["wheel_url"].endswith("wheel.whl")


def test_apply_wheel_update_runs_pip_in_the_current_environment(tmp_path, monkeypatch):
    from scrinium import updater

    wheel = tmp_path / "scrinium-9.9.9-py3-none-any.whl"
    wheel.write_bytes(b"wheel")
    seen = {}

    class Result:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        seen["kwargs"] = kwargs
        return Result()

    monkeypatch.setattr(updater, "download_asset", lambda url, dest: str(wheel))
    monkeypatch.setattr(updater.subprocess, "run", fake_run)
    result = updater.apply_wheel_update(
        {"wheel_url": "https://example.invalid/wheel.whl"}, str(tmp_path),
        python="/venv/python")
    assert result["ok"] is True and result["error"] == ""
    assert seen["cmd"][:4] == ["/venv/python", "-m", "pip", "install"]
    assert "--force-reinstall" in seen["cmd"] and "--no-deps" in seen["cmd"]
    assert seen["cmd"][-1] == str(wheel)
    assert not wheel.exists()


def test_apply_wheel_update_fails_without_wheel_url(tmp_path):
    from scrinium import updater

    result = updater.apply_wheel_update({}, str(tmp_path), python="/venv/python")
    assert result["ok"] is False and result["error"] == "no wheel url"
