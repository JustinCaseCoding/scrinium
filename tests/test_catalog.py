"""the tool catalogue: reading the index, filtering entries, downloading packages"""

from __future__ import annotations

import hashlib
import json

import pytest

from scrinium import bridge, catalog, package, settings

ENTRY = {
    "id": "demo",
    "name": "Demo",
    "version": "1.0.0",
    "description": "A demo tool.",
    "author": "Someone",
    "repo": "owner/toolrepo",
    "asset": "demo.tool",
}

TOOL_SOURCE = '''
NAME = "Demo"

def check():
    return True, ""

def start():
    return {"text": "ok"}
'''


def pages_for(entries, asset_name="demo.tool", asset_bytes=b"PK\x03\x04"):
    index = json.dumps({"schema": 1, "tools": entries}).encode("utf-8")
    release = json.dumps({"assets": [
        {"name": asset_name, "browser_download_url": "https://example.test/" + asset_name}
    ]}).encode("utf-8")
    return {
        catalog.CATALOG_URL: index,
        catalog.RELEASE_URL.format(repo="owner/toolrepo"): release,
        "https://example.test/" + asset_name: asset_bytes,
    }


def serve(monkeypatch, pages):
    def fake(url, max_bytes):
        if url not in pages:
            raise catalog.Error("net")
        data = pages[url]
        if len(data) > max_bytes:
            raise catalog.Error("too_large")
        return data

    monkeypatch.setattr(catalog, "_fetch", fake)


def tool_bytes(tmp_path, name="demo", version="1.0.0"):
    source = tmp_path / name
    source.mkdir(exist_ok=True)
    (source / "__init__.py").write_text(TOOL_SOURCE, encoding="utf-8")
    (source / "tool.json").write_text(json.dumps(
        {"id": "demo", "name": "Demo", "version": version}), encoding="utf-8")
    target = tmp_path / f"{name}.tool"
    package.pack(str(source), str(target), version)
    return target.read_bytes()


def test_entries_keep_valid_rows():
    rows = catalog.entries({"tools": [ENTRY]})
    assert len(rows) == 1
    assert rows[0]["id"] == "demo"
    assert rows[0]["repo"] == "owner/toolrepo"
    assert rows[0]["asset"] == "demo.tool"


@pytest.mark.parametrize("change", [
    {"repo": ""},
    {"asset": "demo.zip"},
    {"asset": "../../demo.tool"},
    {"id": "Demo Tool"},
    {"id": ""},
    {"repo": "no-slash"},
    {"name": ""},
])
def test_entries_drop_broken_rows(change):
    broken = dict(ENTRY, **change)
    assert catalog.entries({"tools": [broken, "junk", 7]}) == []


def test_entries_drop_duplicates():
    second = dict(ENTRY, name="Other name")
    rows = catalog.entries({"tools": [ENTRY, second]})
    assert [row["name"] for row in rows] == ["Demo"]


@pytest.mark.parametrize("payload", [[], "text", {"tools": "no list"}, {}])
def test_entries_reject_foreign_shapes(payload):
    with pytest.raises(catalog.Error):
        catalog.entries(payload)


def test_load_reads_the_catalog(monkeypatch):
    serve(monkeypatch, pages_for([ENTRY]))
    ok, message, rows = catalog.load()
    assert (ok, message) == (True, "ok")
    assert [row["id"] for row in rows] == ["demo"]


def test_load_reports_a_broken_index(monkeypatch):
    serve(monkeypatch, {catalog.CATALOG_URL: b"{not json"})
    assert catalog.load() == (False, "format", [])


def test_load_reports_no_network(monkeypatch):
    serve(monkeypatch, {})
    ok, message, rows = catalog.load()
    assert (ok, message, rows) == (False, "net", [])


def test_load_reports_an_oversized_index(monkeypatch):
    big = b"{" + b" " * (catalog.MAX_INDEX + 1) + b"}"
    serve(monkeypatch, {catalog.CATALOG_URL: big})
    ok, message, _rows = catalog.load()
    assert (ok, message) == (False, "too_large")


def test_asset_url_finds_the_package(monkeypatch):
    serve(monkeypatch, pages_for([ENTRY]))
    assert catalog.asset_url(ENTRY) == "https://example.test/demo.tool"


def test_asset_url_reports_a_missing_package(monkeypatch):
    serve(monkeypatch, pages_for([ENTRY], asset_name="other.tool"))
    with pytest.raises(catalog.Error):
        catalog.asset_url(ENTRY)


def test_download_writes_the_file(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=b"hello"))
    target = tmp_path / "demo.tool"
    assert catalog.download(ENTRY, str(target)) == (True, "ok")
    assert target.read_bytes() == b"hello"


def test_download_refuses_an_oversized_package(monkeypatch, tmp_path):
    big = b"x" * (package.MAX_PACKAGE + 1)
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=big))
    target = tmp_path / "demo.tool"
    ok, message = catalog.download(ENTRY, str(target))
    assert (ok, message) == (False, "too_large")
    assert not target.exists()


def test_entries_keep_an_optional_checksum_and_tag():
    row = dict(ENTRY, sha256="A" * 64, tag="v1.2.0")
    rows = catalog.entries({"tools": [row]})
    assert rows[0]["sha256"] == "a" * 64
    assert rows[0]["tag"] == "v1.2.0"


def test_entries_without_checksum_or_tag_still_load():
    rows = catalog.entries({"tools": [ENTRY]})
    assert (rows[0]["sha256"], rows[0]["tag"]) == ("", "")


@pytest.mark.parametrize("change", [
    {"sha256": "abc"},
    {"sha256": "z" * 64},
    {"tag": "v1; rm -rf"},
    {"tag": ".."},
])
def test_entries_drop_rows_with_a_broken_checksum_or_tag(change):
    broken = dict(ENTRY, **change)
    assert catalog.entries({"tools": [broken]}) == []


def test_asset_url_uses_the_pinned_tag(monkeypatch):
    pinned = dict(ENTRY, tag="v2.0.0")
    pages = pages_for([pinned])
    pages[catalog.TAG_URL.format(repo="owner/toolrepo", tag="v2.0.0")] = \
        pages.pop(catalog.RELEASE_URL.format(repo="owner/toolrepo"))
    serve(monkeypatch, pages)
    assert catalog.asset_url(pinned) == "https://example.test/demo.tool"


def test_download_refuses_a_checksum_mismatch(monkeypatch, tmp_path):
    entry = dict(ENTRY, sha256=catalog.digest(b"other"))
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=b"hello"))
    target = tmp_path / "demo.tool"
    assert catalog.download(entry, str(target)) == (False, "checksum_mismatch")
    assert not target.exists()


def test_download_accepts_a_matching_checksum(monkeypatch, tmp_path):
    entry = dict(ENTRY, sha256=catalog.digest(b"hello"))
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=b"hello"))
    target = tmp_path / "demo.tool"
    assert catalog.download(entry, str(target)) == (True, "ok")
    assert target.read_bytes() == b"hello"


def other_tool_bytes(tmp_path):
    source = tmp_path / "other"
    source.mkdir()
    (source / "__init__.py").write_text(TOOL_SOURCE, encoding="utf-8")
    (source / "tool.json").write_text(json.dumps(
        {"id": "other", "name": "Other", "version": "1.0.0"}), encoding="utf-8")
    target = tmp_path / "other.tool"
    package.pack(str(source), str(target), "1.0.0")
    return target.read_bytes()


def test_catalog_install_refuses_a_row_whose_package_has_another_id(monkeypatch,
                                                                   tmp_path):
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=other_tool_bytes(tmp_path)))
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))

    result = bridge.catalog_install("demo")

    assert (result["ok"], result["message"]) == (False, "id_mismatch")
    assert not (tmp_path / "config" / "tools" / "other").exists()


def test_catalog_install_needs_confirm_to_replace(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=tool_bytes(tmp_path)))
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))
    assert bridge.catalog_install("demo")["ok"] is True

    again = bridge.catalog_install("demo")
    assert again["replace"] is True
    assert again["message"] == "already_installed"

    replaced = bridge.catalog_install("demo", confirm=True)
    assert replaced["ok"] is True, replaced


def test_install_package_needs_confirm_to_replace_a_file(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))
    source = tmp_path / "demo.tool"
    source.write_bytes(tool_bytes(tmp_path))

    assert bridge.install_tool_package(str(source))["ok"] is True
    again = bridge.install_tool_package(str(source))
    assert again["replace"] is True
    assert bridge.install_tool_package(str(source), confirm=True)["ok"] is True


def test_catalog_read_marks_a_newer_version_as_update(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=tool_bytes(tmp_path)))
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))
    assert bridge.catalog_install("demo")["ok"] is True

    newer = dict(ENTRY, version="2.0.0")
    serve(monkeypatch, pages_for([newer], asset_bytes=tool_bytes(tmp_path, "new")))
    row = bridge.catalog_read()["entries"][0]
    assert row["installed"] is True
    assert row["update"] is True


def test_details_show_what_a_file_would_install(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))
    source = tmp_path / "demo.tool"
    source.write_bytes(tool_bytes(tmp_path))

    info = bridge.package_details(str(source))

    assert info["ok"] is True and info["warn"] is True
    assert (info["id"], info["name"], info["version"]) == ("demo", "Demo", "1.0.0")
    assert info["replace"] is False


def test_details_show_what_a_row_would_install():
    info = bridge.catalog_details(ENTRY)
    assert (info["name"], info["version"], info["source"]) == (
        "Demo", "1.0.0", "owner/toolrepo")
    assert info["warn"] is True


def test_state_carries_the_manifest_description(monkeypatch, tmp_path):
    """The tool header shows the description from tool.json, not an empty field."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    source = tmp_path / "config" / "scrinium" / "tools" / "demo"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text(TOOL_SOURCE, encoding="utf-8")
    (source / "tool.json").write_text(json.dumps(
        {"id": "demo", "name": "Demo", "version": "1.0.0",
         "description": "Sorts example files."}), encoding="utf-8")

    tool = bridge.state()["tools"][0]

    assert tool["description"] == "Sorts example files."


def test_state_checksum_is_computed_not_taken_from_the_manifest(monkeypatch, tmp_path):
    """Issue #60: the shown checksum must come from the file, never from tool.json."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    source = tmp_path / "config" / "scrinium" / "tools" / "demo"
    source.mkdir(parents=True)
    (source / "__init__.py").write_text(TOOL_SOURCE, encoding="utf-8")
    manifest = source / "tool.json"
    manifest.write_text(json.dumps(
        {"id": "demo", "name": "Demo", "version": "1.0.0",
         "sha256": "fabricated-value-that-nobody-computed"}), encoding="utf-8")

    tool = bridge.state()["tools"][0]

    assert tool["sha256"] == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert tool["sha256"] != "fabricated-value-that-nobody-computed"


def test_catalog_install_puts_the_tool_in_place(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=tool_bytes(tmp_path)))
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))

    result = bridge.catalog_install("demo")

    assert result["ok"] is True, result
    installed = tmp_path / "config" / "tools" / "demo" / "__init__.py"
    assert installed.is_file()


def test_catalog_install_refuses_unknown_ids(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY]))
    result = bridge.catalog_install("ghost")
    assert (result["ok"], result["message"]) == (False, "unknown_tool")


def test_catalog_read_marks_installed_entries(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=tool_bytes(tmp_path)))
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))

    first = bridge.catalog_read()
    assert [row["installed"] for row in first["entries"]] == [False]

    assert bridge.catalog_install("demo")["ok"] is True
    second = bridge.catalog_read()
    assert [row["installed"] for row in second["entries"]] == [True]


def test_find_by_id_by_repo_and_by_full_repo():
    rows = [{"id": "scr_demo", "repo": "Owner/SCR_demo"},
            {"id": "scr_other", "repo": "Owner/SCR_other"}]
    for token in ("scr_demo", "SCR_demo", "owner/scr_demo", "scr_demo.tool"):
        assert catalog.find(rows, token)["id"] == "scr_demo"
    assert catalog.find(rows, "nope") is None
    assert catalog.find(rows, "") is None


def test_update_tool_reports_old_and_new_version(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY], asset_bytes=tool_bytes(tmp_path)))
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))
    assert bridge.catalog_install("demo")["ok"] is True

    newer = dict(ENTRY, version="2.0.0")
    serve(monkeypatch, pages_for([newer],
                                 asset_bytes=tool_bytes(tmp_path, "new", "2.0.0")))
    result = bridge.update_tool("demo")

    assert result["ok"] is True, result
    assert (result["old"], result["new"]) == ("1.0.0", "2.0.0")
    assert "1.0.0 -> 2.0.0" in result["text"]


def test_catalog_read_uses_the_online_copy_first(monkeypatch, tmp_path):
    serve(monkeypatch, pages_for([ENTRY]))
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))
    cache = tmp_path / "config" / "cache"
    cache.mkdir(parents=True)
    (cache / "catalog.json").write_text(json.dumps(
        {"tools": [dict(ENTRY, version="0.9.0")]}), encoding="utf-8")

    data = bridge.catalog_read()

    assert data["ok"] is True and data["message"] == "online"
    assert data["entries"][0]["version"] == "1.0.0"


def test_catalog_read_falls_back_to_the_disk_copy(monkeypatch, tmp_path):
    serve(monkeypatch, {})
    monkeypatch.setattr(settings, "config_dir", lambda: str(tmp_path / "config"))
    cache = tmp_path / "config" / "cache"
    cache.mkdir(parents=True)
    (cache / "catalog.json").write_text(json.dumps({"tools": [ENTRY]}),
                                        encoding="utf-8")

    data = bridge.catalog_read()

    assert data["ok"] is True and data["message"] == "cache"
    assert data["entries"][0]["id"] == "demo"
