"""Reads the public tool catalogue and downloads packages from tool repos."""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request

from .package import MAX_PACKAGE

CATALOG_URL = ("https://raw.githubusercontent.com/"
               "JustinCaseCoding/SCR_index/main/catalog.json")
RELEASE_URL = "https://api.github.com/repos/{repo}/releases/latest"
TAG_URL = "https://api.github.com/repos/{repo}/releases/tags/{tag}"
TIMEOUT = 10
MAX_INDEX = 1024 * 1024
FIELDS = ("id", "name", "repo", "asset")
ID_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789_-")
SUFFIX = ".tool"
TAG_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-/")
SHA256_RE = re.compile(r"[0-9a-f]{64}")


class Error(Exception):
    pass


def _fetch(url: str, max_bytes: int) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": "scrinium",
        "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            data = res.read(max_bytes + 1)
    except Exception as exc:
        raise Error("net") from exc
    if len(data) > max_bytes:
        raise Error("too_large")
    return data


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_sha256(value: object) -> str:
    """An empty string for an unusable checksum, else 64 lowercase hex digits."""
    text = _text(value).lower()
    if text.startswith("sha256:"):
        text = text[len("sha256:"):]
    return text if SHA256_RE.fullmatch(text) else ""


def valid_tag(value: object) -> str:
    tag = _text(value)
    return tag if tag and set(tag) <= TAG_CHARS and ".." not in tag else ""


def entries(data: object) -> list[dict]:
    if not isinstance(data, dict):
        raise Error("format")
    rows = data.get("tools")
    if not isinstance(rows, list):
        raise Error("format")

    clean: list[dict] = []
    seen: set[str] = set()

    for row in rows:
        if not isinstance(row, dict):
            continue
        vals = {field: _text(row.get(field)) for field in FIELDS}
        if not all(vals.values()):
            continue

        ident = vals["id"]
        if not set(ident) <= ID_CHARS or ident in seen:
            continue

        repo = vals["repo"]
        if repo.count("/") != 1 or repo.startswith("/") or repo.endswith("/"):
            continue

        asset = os.path.basename(vals["asset"])
        if not asset.endswith(SUFFIX) or "/" in vals["asset"]:
            continue

        checked = _text(row.get("sha256"))
        sha256 = normalize_sha256(checked)
        if checked and not sha256:
            continue

        if row.get("tag") not in (None, "") and not valid_tag(row.get("tag")):
            continue

        seen.add(ident)
        clean.append({
            "id": ident,
            "name": vals["name"],
            "repo": repo,
            "asset": asset,
            "version": _text(row.get("version")),
            "description": _text(row.get("description")),
            "author": _text(row.get("author")),
            "sha256": sha256,
            "tag": valid_tag(row.get("tag")),
        })

    return clean


def load(url: str = CATALOG_URL) -> tuple[bool, str, list[dict]]:
    try:
        data = json.loads(_fetch(url, MAX_INDEX).decode("utf-8"))
        return True, "ok", entries(data)
    except Error as err:
        return False, str(err), []
    except (ValueError, UnicodeDecodeError):
        return False, "format", []


def find(rows: list[dict], token: str) -> dict | None:
    """One entry by id, by repo name or by owner/repo, case does not matter."""
    wanted = str(token or "").strip().lower()
    for suffix in (".tool", ".git"):
        if wanted.endswith(suffix):
            wanted = wanted[: -len(suffix)]
    if not wanted:
        return None
    for row in rows:
        ident = str(row.get("id") or "").lower()
        repo = str(row.get("repo") or "").lower()
        if wanted in (ident, repo, repo.rsplit("/", 1)[-1]):
            return row
    return None


def release_url(entry: dict) -> str:
    """The latest release, or the pinned one when the row names a tag."""
    repo = _text(entry.get("repo"))
    if not repo:
        raise Error("format")
    tag = valid_tag(entry.get("tag"))
    if tag:
        return TAG_URL.format(repo=repo, tag=urllib.parse.quote(tag, safe="/"))
    return RELEASE_URL.format(repo=repo)


def asset_url(entry: dict) -> str:
    repo = _text(entry.get("repo"))
    asset = _text(entry.get("asset"))
    if not repo or not asset:
        raise Error("format")
    try:
        data = json.loads(_fetch(release_url(entry),
                                 MAX_INDEX).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise Error("format")
    for item in data.get("assets") or []:
        if not isinstance(item, dict) or item.get("name") != asset:
            continue
        url = item.get("browser_download_url")
        if isinstance(url, str) and url.startswith("https://"):
            return url
    raise Error("missing_asset")


def download(entry: dict, target: str) -> tuple[bool, str]:
    try:
        data = _fetch(asset_url(entry), MAX_PACKAGE)
    except Error as err:
        return False, str(err)
    expected = normalize_sha256(entry.get("sha256"))
    if expected and digest(data) != expected:
        return False, "checksum_mismatch"
    try:
        with open(target, "wb") as handle:
            handle.write(data)
    except OSError:
        return False, "unreadable"
    return True, "ok"
