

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


def test_prerelease_numbers_sort_numerically():
    from scrinium import updater

    assert updater.parse_version("0.3.1-alpha.10") > updater.parse_version("0.3.1-alpha.9")
    assert updater.is_newer("v0.4.0-beta.10", "0.4.0-beta.9")
    assert updater.is_newer("v0.4.0-alpha.2", "0.4.0-alpha.1")
    assert not updater.is_newer("v0.4.0-alpha.9", "0.4.0-alpha.10")


def test_alpha_ranks_below_beta_and_below_the_release():
    from scrinium import updater

    assert updater.parse_version("2.0.0-alpha.10") < updater.parse_version("2.0.0-beta.1")
    assert updater.parse_version("2.0.0-beta.2") < updater.parse_version("2.0.0")
    assert updater.parse_version("2.0.0-alpha") < updater.parse_version("2.0.0-alpha.1")


def test_fetch_latest_lets_a_network_error_through(monkeypatch):
    import pytest

    from scrinium import updater

    def boom(url):
        raise OSError("offline")

    monkeypatch.setattr(updater, "_get_json", boom)
    with pytest.raises(OSError):
        updater._fetch_latest()


def test_offline_keeps_the_cached_version_and_reports_the_error(tmp_path, monkeypatch):
    from scrinium import updater

    cfg = str(tmp_path)
    updater.write_cache(cfg, {"checked_at": 1.0, "version": "v9.9.9", "url": "u",
                              "notes": "n", "size_h": "1 MB", "wheel_url": "w"})

    def boom(*_a, **_k):
        raise OSError("offline")

    monkeypatch.setattr(updater, "_fetch_latest", boom)
    info = updater.check_for_update(cfg, current="2.0.0", force=True)
    assert info["available"] is True
    assert info["version"] == "v9.9.9"
    assert "offline" in info["error"]
    assert info["wheel_url"] == "w" and info["size_h"] == "1 MB"
    assert updater.read_cache(cfg)["version"] == "v9.9.9", "offline cleared the cache"


def test_offline_without_a_cache_is_an_error_not_up_to_date(tmp_path, monkeypatch):
    from scrinium import updater

    def boom(*_a, **_k):
        raise OSError("offline")

    monkeypatch.setattr(updater, "_fetch_latest", boom)
    info = updater.check_for_update(str(tmp_path), current="2.0.0", force=True)
    assert info["available"] is False
    assert info["error"]
    assert "fehlgeschlagen" in updater.describe(info, "de")
