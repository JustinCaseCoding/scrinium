"""Installs ``.tool`` packages: a zip with ``tool.json`` and ``__init__.py``."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile

EXTENSIONS = (".tool", ".tol")

ALLOWED = (".py", ".json", ".md", ".txt", ".svg", ".png", ".ico", ".csv")

REQUIRED = ("id", "name", "version")

MAX_PACKAGE = 8 * 1024 * 1024

BACKUP_SUFFIX = ".old"

DATA_FIELD = "data"

TEMP_PREFIX = ".tol_"

LEFTOVER_PREFIX = ".old_"


def _safe(rel: str) -> bool:
    """No absolute paths, no drive letters, no .., no backslashes."""
    if not rel or rel.startswith("/") or "\\" in rel or ":" in rel:
        return False
    return ".." not in rel.split("/")


def _root(names: list[str]) -> str:
    """A package may keep everything in one top folder; that folder goes away."""
    if not names:
        return ""
    first = {n.split("/")[0] for n in names}
    if len(first) == 1 and all("/" in n for n in names):
        return first.pop() + "/"
    return ""


def _relative(names: list[str], root: str) -> list[str]:
    rel = []
    for name in names:
        short = name[len(root):] if root and name.startswith(root) else name
        rel.append(short)
    return rel


def check(path: str) -> tuple[bool, str, dict]:
    """Reads the manifest without unpacking. Returns (ok, message, manifest)."""
    path = str(path or "").strip()
    if not path or not os.path.isfile(path):
        return False, "missing_file", {}
    if os.path.getsize(path) > MAX_PACKAGE:
        return False, "package_too_large", {}
    if not zipfile.is_zipfile(path):
        return False, "not_a_package", {}

    try:
        with zipfile.ZipFile(path) as zf:
            names = [i.filename for i in zf.infolist() if not i.is_dir()]
            if sum(i.file_size for i in zf.infolist()) > MAX_PACKAGE * 4:
                return False, "package_too_large", {}
            root = _root(names)
            rel = _relative(names, root)
            if not all(_safe(r) for r in rel):
                return False, "unsafe_path", {}
            if not all(os.path.splitext(r)[1].lower() in ALLOWED for r in rel):
                return False, "file_not_allowed", {}
            if "tool.json" not in rel:
                return False, "no_manifest", {}
            if "__init__.py" not in rel:
                return False, "no_tool", {}
            raw = zf.read(root + "tool.json")
    except (OSError, zipfile.BadZipFile) as exc:
        return False, "unreadable", {"error": str(exc)}

    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False, "no_manifest", {}

    if not isinstance(manifest, dict):
        return False, "no_manifest", {}
    for field in REQUIRED:
        if not str(manifest.get(field, "")).strip():
            return False, "incomplete_manifest", {"field": field}

    ident = str(manifest["id"]).strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", ident):
        return False, "incomplete_manifest", {"field": "id"}
    return True, "ok", manifest


def file_checksum(path: str) -> str:
    """Computed sha256 of a package file as 64 lowercase hex digits, empty on error."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return ""
    return digest.hexdigest()


def installed(base: str, ident: str) -> bool:
    """True when ``base/<ident>`` already holds an installed tool."""
    return bool(ident) and os.path.isdir(os.path.join(base, ident))


def _data_dir(manifest: dict, base: str) -> str | None:
    """Folder a tool keeps its own data in, outside the replaced files."""
    raw = str(manifest.get(DATA_FIELD, "") or "").strip()
    if not raw or not _safe(raw):
        return None
    parts = raw.split("/")
    if any(part.startswith(".") for part in parts):
        return None
    folder = os.path.normpath(os.path.join(base, *parts))
    root = os.path.normpath(base)
    if folder == root or os.path.dirname(folder) == root:
        return None
    return folder


def _remove(path: str) -> None:
    """Deletes a folder or file, ignoring anything that is not ours."""
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.unlink(path)
    except OSError:
        pass


def _stow(data: str | None, target: str, temp: str) -> str:
    """Moves a tool's data out of the old folder before the swap.

    Returns where the data is parked until the new files are in place.
    """
    if not data:
        return ""
    parked = temp + ".data"
    if os.path.exists(parked):
        _remove(parked)
    if os.path.isdir(data):
        shutil.move(data, parked)
    return parked


def _unstow(data: str | None, parked: str) -> None:
    """Puts the data back into the installed folder."""
    if not parked or not data or not os.path.exists(parked):
        return
    if os.path.exists(data):
        _remove(data)
    os.makedirs(os.path.dirname(data), exist_ok=True)
    try:
        os.replace(parked, data)
    except OSError:
        shutil.move(parked, data)


def _drop_inside(target: str, data: str | None) -> None:
    """Removes a packaged data folder so local data is never overwritten."""
    if not data:
        return
    relative = os.path.relpath(data, target)
    if relative.startswith(os.pardir + os.sep) or relative == os.pardir:
        return
    _remove(data)


def _swap(target: str, temp: str) -> None:
    """Moves the stage into place through ``<target>.old``.

    The old folder is renamed, never deleted before the new files land.
    A failed second rename puts the backup back and raises. A backup that
    cannot be removed afterwards is left for :func:`_clean_backup`.
    """
    backup = target + BACKUP_SUFFIX
    _remove(backup)
    moved = False
    if os.path.isdir(target):
        os.replace(target, backup)
        moved = True
    try:
        os.replace(temp, target)
    except OSError:
        if moved:
            try:
                os.replace(backup, target)
            except OSError:
                pass
        raise
    if moved:
        shutil.rmtree(backup, ignore_errors=True)


def _clean_backup(target: str) -> None:
    """Removes the backup the swap could not delete (locked file)."""
    backup = target + BACKUP_SUFFIX
    if os.path.isdir(backup):
        shutil.rmtree(backup, ignore_errors=True)


def _clean_leftovers(base: str, skip: str = "") -> None:
    """Removes stale staging folders from an interrupted earlier run."""
    try:
        entries = os.listdir(base)
    except OSError:
        return
    for entry in entries:
        if not entry.startswith((TEMP_PREFIX, LEFTOVER_PREFIX)):
            continue
        path = os.path.join(base, entry)
        if skip and os.path.abspath(path) == os.path.abspath(skip):
            continue
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)


def install(path: str, base: str) -> dict:
    """Unpacks a package into ``base/<id>`` and returns the result.

    A repeat install swaps through ``<target>.old`` and puts the backup
    back when the swap fails. Local data the tool keeps in its data folder
    survives the update; anything a package ships there is discarded.
    """
    ok, message, manifest = check(path)
    if not ok:
        return {"ok": False, "message": message, "manifest": manifest}

    ident = str(manifest["id"]).strip()
    target = os.path.join(base, ident)
    data = _data_dir(manifest, base)

    os.makedirs(base, exist_ok=True)
    _clean_leftovers(base)
    temp = tempfile.mkdtemp(prefix=TEMP_PREFIX, dir=base)
    parked = ""
    try:
        with zipfile.ZipFile(path) as zf:
            names = [i.filename for i in zf.infolist() if not i.is_dir()]
            root = _root(names)
            for name in names:
                short = name[len(root):] if root and name.startswith(root) else name
                if not _safe(short) or short.startswith("__pycache__"):
                    continue
                file_path = os.path.join(temp, short.replace("/", os.sep))
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                with zf.open(name) as source, open(file_path, "wb") as sink:
                    shutil.copyfileobj(source, sink)
        _drop_inside(temp, data)
        parked = _stow(data, target, temp)
        _swap(target, temp)
    except (OSError, zipfile.BadZipFile) as exc:
        _unstow(data, parked)
        _remove(temp)
        _clean_leftovers(base, skip=parked)
        return {"ok": False, "message": "unreadable", "error": str(exc),
                "path": target}

    _unstow(data, parked)
    _clean_leftovers(base, skip=parked)
    _clean_backup(target)

    return {
        "ok": True,
        "message": "ok",
        "path": target,
        "id": ident,
        "name": str(manifest.get("name", ident)),
        "version": str(manifest.get("version", "")),
        "beta": bool(manifest.get("beta", False)),
        "manifest": manifest,
    }


def pack(source: str, out_path: str, version: str = "1.0.0") -> str:
    """Packs a tool folder into a ``.tool`` file - used by tests and tooling.

    A ``tool.json`` inside the folder wins over the generated one, so a tool
    can carry its own id, name and source. The version argument still
    overrides the version in that file.
    """
    source = os.path.abspath(source)
    name = os.path.basename(source.rstrip(os.sep)).lstrip("_")
    manifest = {"id": name, "name": name, "version": version}
    own = os.path.join(source, "tool.json")
    if os.path.isfile(own):
        try:
            with open(own, encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                manifest.update(raw)
        except (OSError, ValueError):
            pass
    manifest["version"] = version

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{name}/tool.json",
                    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        for root, _dirs, files in os.walk(source):
            for file in sorted(files):
                if file.endswith(".pyc") or "__pycache__" in root:
                    continue
                full = os.path.join(root, file)
                rel = os.path.relpath(full, source).replace(os.sep, "/")
                if rel == "tool.json":
                    continue
                if os.path.splitext(file)[1].lower() not in ALLOWED:
                    continue
                zf.write(full, f"{name}/{rel}")
    return out_path
