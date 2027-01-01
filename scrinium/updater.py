
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

from . import APP_NAME, REPO
from . import i18n
from .util import atomic_write_json, human_size, now, read_json, ts_human

API_LIST = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
CACHE_FILE = "update-check.json"
CACHE_TTL = 3 * 3600
TIMEOUT = 8

UA = f"{APP_NAME}-updater"

LOG = logging.getLogger(__name__)


def source_root() -> str:
    """The git checkout the running package lives in, empty when there is none."""
    import scrinium

    root = os.path.dirname(os.path.dirname(os.path.abspath(scrinium.__file__)))
    return root if os.path.isdir(os.path.join(root, ".git")) else ""


def pull_source(root: str) -> tuple[bool, str]:
    try:
        proc = subprocess.run(["git", "-C", root, "pull", "--ff-only"],
                              capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    text = (proc.stdout or proc.stderr or "").strip().splitlines()
    return proc.returncode == 0, text[-1] if text else f"git exited {proc.returncode}"


def parse_version(text: str) -> tuple:
    raw = str(text or "").strip().lstrip("vV")
    m = re.match(r"^(\d+(?:\.\d+)*)", raw)
    nums = tuple(int(p) for p in m.group(1).split(".")) if m else (0,)
    tag = raw[m.end():].strip("-_+") if m else raw
    if not tag:
        return nums + ((0,),)
    # split the prerelease into letter and digit runs so alpha.10 > alpha.9
    parts: list[tuple[int, int]] = []
    for run in re.findall(r"\d+|[^\d]+", tag[:24]):
        if run.isdigit():
            parts.append((1, int(run)))
        else:
            parts.append((0, ord(run[0])))
    return nums + ((-1,),) + tuple(parts)


def is_newer(remote: str, local: str) -> bool:
    return parse_version(remote) > parse_version(local)


def _get_json(url: str, timeout: int = TIMEOUT):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _fetch_latest() -> dict:
    """The newest release; a broken network raises instead of looking current."""
    releases = _get_json(API_LIST)
    if not isinstance(releases, list):
        raise ValueError("unexpected release list")
    if not releases:
        return {}

    usable = [r for r in releases if isinstance(r, dict)
              and not r.get("draft") and r.get("tag_name")]
    if not usable:
        return {}
    return max(usable, key=lambda r: parse_version(r["tag_name"]))


def cache_path(cfg_dir: str) -> str:
    return os.path.join(cfg_dir, CACHE_FILE)


def read_cache(cfg_dir: str) -> dict:
    return read_json(cache_path(cfg_dir), {}) or {}


def write_cache(cfg_dir: str, data: dict) -> None:
    try:
        atomic_write_json(cache_path(cfg_dir), data)
    except OSError:
        LOG.exception("update cache not written")


def clear_cache(cfg_dir: str) -> None:
    try:
        os.unlink(cache_path(cfg_dir))
    except OSError:
        pass


def pick_asset(release: dict) -> dict | None:
    assets = release.get("assets") or []
    if not assets:
        return None

    def rank(a: dict) -> int:
        name = (a.get("name") or "").lower()
        if not name.endswith(".exe"):
            return 3
        return 1 if ("setup" in name or "install" in name) else 0

    exes = [a for a in assets if rank(a) < 3]
    if not exes:
        return assets[0]
    return sorted(exes, key=lambda a: (rank(a), a.get("name", "")))[0]


def pick_wheel(release: dict) -> dict | None:
    assets = release.get("assets") or []
    wheels = [a for a in assets if (a.get("name") or "").lower().endswith(".whl")]
    if not wheels:
        return None
    return sorted(wheels, key=lambda a: (
        0 if (a.get("name") or "").lower().startswith("scrinium-") else 1,
        a.get("name", ""),
    ))[0]


def _cached_fields(cache: dict) -> dict:
    return {
        "url": cache.get("url", ""),
        "notes": cache.get("notes", ""),
        "size_h": cache.get("size_h", ""),
        "size": int(cache.get("size") or 0),
        "asset_name": cache.get("asset_name", ""),
        "asset_digest": cache.get("asset_digest", ""),
        "wheel_url": cache.get("wheel_url", ""),
    }


def check_for_update(cfg_dir: str, current: str | None = None,
                    force: bool = False, lang: str = "en") -> dict:
    from . import VERSION

    current = current or VERSION
    cache = read_cache(cfg_dir)
    checked = float(cache.get("checked_at") or 0)

    if not force and checked and (now() - checked) < CACHE_TTL:
        remote = cache.get("version")
        if remote:
            return {
                "available": is_newer(remote, current),
                "current": current,
                "version": remote,
                "checked_at": checked,
                "cached": True,
                **_cached_fields(cache),
            }

    try:
        release = _fetch_latest()
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as exc:
        return {
            "available": bool(cache.get("version")) and
                         is_newer(cache["version"], current),
            "current": current,
            "version": cache.get("version", ""),
            "checked_at": checked,
            "error": str(exc),
            "cached": bool(cache.get("version")),
            **_cached_fields(cache),
        }

    tag = release.get("tag_name") or release.get("name") or ""
    asset = pick_asset(release)
    wheel = pick_wheel(release)
    info = {
        "available": is_newer(tag, current) if tag else False,
        "current": current,
        "version": tag,
        "url": release.get("html_url", ""),
        "notes": (release.get("body") or "")[:4000],
        "size_h": human_size(int(asset.get("size") or 0)) if asset else "",
        "size": int(asset.get("size") or 0) if asset else 0,
        "asset_url": asset.get("browser_download_url", "") if asset else "",
        "asset_name": asset.get("name", "") if asset else "",
        "asset_digest": asset.get("digest", "") if asset else "",
        "wheel_url": wheel.get("browser_download_url", "") if wheel else "",
        "published": release.get("published_at", ""),
        "checked_at": now(),
    }
    write_cache(cfg_dir, {
        "checked_at": info["checked_at"],
        "version": tag,
        "url": info["url"],
        "notes": info["notes"],
        "size_h": info["size_h"],
        "size": info["size"],
        "asset_name": info["asset_name"],
        "asset_digest": info["asset_digest"],
        "wheel_url": info["wheel_url"],
    })
    return info


def describe(info: dict, lang: str = "en") -> str:
    tr = i18n.T(lang)
    if info.get("error"):
        return tr("update.check_failed", msg=info["error"])
    if info.get("available"):
        return tr("update.available", version=info["version"],
                  current=info["current"])
    return tr("update.current", current=info["current"])


def download_asset(url: str, dest_dir: str, timeout: int = 60,
                   progress=None) -> str | None:
    if not url:
        return None
    os.makedirs(dest_dir, exist_ok=True)
    target = os.path.join(dest_dir, os.path.basename(url.split("?")[0]) or "scrinium_update.exe")
    tmp = target + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, "wb") as fh:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = resp.read(64 * 512)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                if progress is not None and total:
                    progress(done, total)
        os.replace(tmp, target)
        return target
    except (urllib.error.URLError, OSError, ValueError):
        try:
            os.unlink(tmp)
        except OSError:
            pass
        return None


def apply_wheel_update(info: dict, install_dir: str, python: str | None = None) -> dict:
    url = info.get("wheel_url") or ""
    if not url:
        return {"ok": False, "path": "", "error": "no wheel url"}
    payload = download_asset(url, os.path.join(install_dir, "_update"))
    if not payload:
        return {"ok": False, "path": "", "error": "download failed"}
    python = python or sys.executable
    cmd = [python, "-m", "pip", "install", "--disable-pip-version-check",
           "--quiet", "--force-reinstall", "--no-deps", payload]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "path": payload, "error": str(exc)}
    ok = proc.returncode == 0
    text = (proc.stderr or proc.stdout or "").strip().splitlines()
    error = "" if ok else (text[-1] if text else f"pip exited {proc.returncode}")
    try:
        os.unlink(payload)
    except OSError:
        pass
    return {"ok": ok, "path": payload, "error": error}


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return ""
    return digest.hexdigest()


def _verify_payload(payload: str, info: dict) -> str:
    """An empty string when the download matches what the release announced."""
    expected = str(info.get("asset_digest") or "").strip().lower()
    if expected.startswith("sha256:"):
        expected = expected[len("sha256:"):]
    got = _sha256(payload)
    if expected:
        if not got:
            return "checksum unreadable"
        if got != expected:
            return "checksum mismatch"
        return ""
    size = int(info.get("size") or 0)
    if size and os.path.getsize(payload) != size:
        return "size mismatch"
    return ""


def _launch(exe: str) -> None:
    try:
        if os.name == "nt":
            os.startfile(exe)
        else:
            subprocess.Popen([exe], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def apply_update(info: dict, install_dir: str, launch: bool = True) -> dict:
    """Swap the running exe for the released one, with a rollback path."""
    from . import PORTABLE_NAME

    url = info.get("asset_url") or ""
    if not url:
        return {"ok": False, "path": "", "error": "no asset url"}

    install_dir = os.path.abspath(install_dir)
    dest = os.path.join(install_dir, PORTABLE_NAME + ".exe")
    backup = dest + ".old"
    try:
        os.makedirs(os.path.join(install_dir, "_update"), exist_ok=True)
    except OSError as exc:
        return {"ok": False, "path": dest, "error": str(exc)}

    payload = download_asset(url, os.path.join(install_dir, "_update"))
    if not payload:
        return {"ok": False, "path": dest, "error": "download failed"}

    def fail(message: str, drop_payload: bool = True) -> dict:
        if drop_payload:
            try:
                os.unlink(payload)
            except OSError:
                pass
        return {"ok": False, "path": dest, "error": message}

    problem = _verify_payload(payload, info)
    if problem:
        return fail(problem)
    target = os.path.abspath(os.fspath(payload))
    if os.path.normcase(os.path.dirname(target)) == os.path.normcase(install_dir):
        return fail("payload is the installed exe", drop_payload=False)

    if os.path.exists(dest):
        try:
            os.replace(dest, backup)
        except OSError as exc:
            return fail(f"cannot replace {dest}: {exc}")

    try:
        shutil.copy2(payload, dest)
    except OSError as exc:
        if os.path.exists(backup):
            try:
                os.replace(backup, dest)
            except OSError:
                pass
        return fail(f"copy failed: {exc}")

    try:
        os.unlink(payload)
    except OSError:
        pass
    try:
        from .installer import register_uninstall

        register_uninstall(install_dir)
    except Exception:
        LOG.exception("update: uninstall entry not registered")
    if launch:
        _launch(dest)
    return {"ok": True, "path": dest, "error": ""}