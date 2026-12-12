"""Installs ``.tool`` packages: a zip with ``tool.json`` and ``__init__.py``."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile

EXTENSIONS = (".tool", ".tol")

ALLOWED = (".py", ".json", ".md", ".txt", ".svg", ".png", ".ico", ".csv")

REQUIRED = ("id", "name", "version")

MAX_PACKAGE = 8 * 1024 * 1024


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
        return False, "DATEI FEHLT", {}
    if os.path.getsize(path) > MAX_PACKAGE:
        return False, "PAKET ZU GROSS", {}
    if not zipfile.is_zipfile(path):
        return False, "KEIN PAKET", {}

    try:
        with zipfile.ZipFile(path) as zf:
            names = [i.filename for i in zf.infolist() if not i.is_dir()]
            if sum(i.file_size for i in zf.infolist()) > MAX_PACKAGE * 4:
                return False, "PAKET ZU GROSS", {}
            root = _root(names)
            rel = _relative(names, root)
            if not all(_safe(r) for r in rel):
                return False, "UNSICHERER PFAD", {}
            if not all(os.path.splitext(r)[1].lower() in ALLOWED for r in rel):
                return False, "UNERLAUBTE DATEI", {}
            if "tool.json" not in rel:
                return False, "KEIN MANIFEST", {}
            if "__init__.py" not in rel:
                return False, "KEIN WERKZEUG", {}
            raw = zf.read(root + "tool.json")
    except (OSError, zipfile.BadZipFile) as exc:
        return False, "NICHT LESBAR", {"fehler": str(exc)}

    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return False, "KEIN MANIFEST", {}

    if not isinstance(manifest, dict):
        return False, "KEIN MANIFEST", {}
    for field in REQUIRED:
        if not str(manifest.get(field, "")).strip():
            return False, "MANIFEST UNVOLLSTAENDIG", {"feld": field}

    ident = str(manifest["id"]).strip()
    if not ident.replace("_", "").replace("-", "").isalnum():
        return False, "MANIFEST UNVOLLSTAENDIG", {"feld": "id"}
    return True, "OK", manifest


def install(path: str, base: str) -> dict:
    """Unpacks a package into ``base/<id>`` and returns the result."""
    ok, message, manifest = check(path)
    if not ok:
        return {"ok": False, "meldung": message, "manifest": manifest}

    ident = str(manifest["id"]).strip()
    target = os.path.join(base, ident)
    if os.path.isdir(target):
        return {"ok": False, "meldung": "SCHON INSTALLIERT",
                "pfad": target, "manifest": manifest}

    os.makedirs(base, exist_ok=True)
    temp = tempfile.mkdtemp(prefix=".tol_", dir=base)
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
        os.replace(temp, target)
    except (OSError, zipfile.BadZipFile) as exc:
        shutil.rmtree(temp, ignore_errors=True)
        return {"ok": False, "meldung": "NICHT LESBAR", "fehler": str(exc)}

    return {
        "ok": True,
        "meldung": "OK",
        "pfad": target,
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
