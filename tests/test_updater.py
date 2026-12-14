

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
