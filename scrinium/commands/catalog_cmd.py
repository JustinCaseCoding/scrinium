"""`scrinium catalog`: list, install, remove."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile
from .. import catalog
from .. import package
from .. import settings as settings_mod

from .output import _plural, err_out, out, table
from .shared import _cache_dir, _cached_package, _catalog_rows, _find_tool, _resolve_installed, _rows, _size, _tool_id, _tools_base



def catalog_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium catalog",
        description="Browse the catalogue, install and switch tools.",
        epilog="works offline: the last catalogue and every installed "
               "package are kept on disk.",
    )
    p.add_argument("action", nargs="?", default="list",
                   choices=("list", "install", "uninstall", "enable",
                            "disable", "desc", "update", "cache"))
    p.add_argument("words", nargs="*", help="tool id, or a filter")
    p.add_argument("--json", action="store_true", dest="as_json")
    p.add_argument("--purge", action="store_true",
                   help="with uninstall: delete the tool folder too")
    args = p.parse_args(argv)

    cfg = settings_mod.Settings.load()

    if args.action == "cache":
        folder = _cache_dir()
        files = sorted(f for f in os.listdir(folder) if f.endswith(".tool"))
        if args.as_json:
            out(json.dumps(files, indent=2, ensure_ascii=False))
            return 0
        if not files:
            out("no packages cached")
            return 0
        table([["PACKAGE", "SIZE"]] +
              [[f, _size(os.path.join(folder, f))] for f in files])
        return 0

    ok, message, rows = _catalog_rows(refresh=args.action == "update")
    if not ok:
        err_out(f"catalogue unreachable: {message}")
        return 1

    managed = _rows(rows, cfg)

    if args.action == "update":
        if message == "cache":
            if args.as_json:
                out(json.dumps({"updated": False, "error": "offline",
                                "tools": len(managed)},
                               indent=2, ensure_ascii=False))
            else:
                err_out("offline: could not reach the catalogue, "
                        f"the old copy with {_plural(len(managed))} is used")
            return 1
        if args.as_json:
            out(json.dumps(managed, indent=2, ensure_ascii=False))
            return 0
        out(f"catalogue updated: {_plural(len(managed))}")
        return 0

    if args.action == "list":
        wanted = (args.words[0].lower() if args.words else "all")
        if wanted in ("enabled", "disabled"):
            picks = [r["id"] for r in managed
                     if r["installed"]
                     and r["enabled"] == (wanted == "enabled")]
            label = "Enabled" if wanted == "enabled" else "Disabled"
            if args.as_json:
                out(json.dumps(picks, indent=2, ensure_ascii=False))
            else:
                out(f"{label}: {', '.join(picks) if picks else '-'}")
            return 0
        if wanted not in ("all", "available"):
            err_out(f"list filter is all, enabled or disabled, not {wanted}")
            return 2
        if args.as_json:
            out(json.dumps(managed, indent=2, ensure_ascii=False))
            return 0
        if message == "cache":
            err_out("catalogue: offline, showing the copy kept on disk")
        if not managed:
            out("catalogue is empty")
            return 0
        if wanted == "available":
            managed = [r for r in managed if not r["installed"]]
        if not managed:
            out("nothing left to install")
            return 0
        table([["ID", "VERSION", "STATE", "NAME"]] +
              [[r["id"], r["version"] or "-",
                "enabled" if r["enabled"] else
                ("disabled" if r["installed"] else "available"),
                r["name"] or "-"] for r in managed])
        return 0

    if not args.words:
        err_out(f"{args.action} needs a tool id")
        return 2
    target = args.words[0]

    if args.action == "desc":
        hit = catalog.find(rows, target)
        row = None
        if hit:
            row = next((r for r in managed if r["id"] == hit["id"]), None)
        if row is None:
            row = next((r for r in managed if r["id"].lower() == target.lower()),
                       None)
        if row is None:
            err_out(f"no such entry: {target}")
            return 2
        entry = _find_tool(cfg, row["id"])
        fields = [
            ["id", row["id"]],
            ["name", row["name"]],
            ["version", row["version"]],
            ["state", "enabled" if row["enabled"] else
             ("disabled" if row["installed"] else "not installed")],
        ]
        if entry:
            fields.append(["path", entry.get("path", "")])
        known = next((r for r in rows if str(r.get("id")) == row["id"]), {})
        for key in ("repo", "summary", "description", "author", "size"):
            if known.get(key):
                fields.append([key, str(known[key])])
        if args.as_json:
            out(json.dumps(dict(fields), indent=2, ensure_ascii=False))
            return 0
        table(fields, gap=4)
        return 0

    if args.action == "install":
        return _install(cfg, target, args.as_json)

    if args.action in ("enable", "disable"):
        entry = _resolve_installed(cfg, target)
        if entry is None:
            err_out(f"not installed: {target}")
            err_out("install it first: scrinium catalog install " + target)
            return 2
        tool_id = _tool_id(entry)
        cfg.toggle_tool(tool_id, args.action == "enable")
        cfg.save()
        out(f"{tool_id} {'enabled' if args.action == 'enable' else 'disabled'}")
        return 0

    if args.action == "uninstall":
        entry = _resolve_installed(cfg, target)
        if entry is None:
            err_out(f"not installed: {target}")
            return 2
        tool_id = _tool_id(entry)
        where = str(entry.get("path") or "")
        cfg.tool_remove(where)
        cfg.save()
        if args.purge and where and os.path.isdir(where):
            shutil.rmtree(where, ignore_errors=True)
            out(f"uninstalled {tool_id}, files deleted")
        else:
            out(f"uninstalled {tool_id}, files kept")
        return 0

    return 2


def _install(cfg, target: str, as_json: bool) -> int:
    local = os.path.abspath(os.path.expanduser(target))
    if os.path.isfile(local):
        return _install_file(cfg, local, as_json, origin="file")

    ok, _message, rows = _catalog_rows()
    row = catalog.find(rows, target) if ok else None

    if row is not None:
        tool_id = str(row.get("id"))
        version = str(row.get("version") or "")
        cached = _cached_package(tool_id, version) or _cached_package(tool_id)
        if cached:
            return _install_file(cfg, cached, as_json, origin="cache")
        return _install_download(cfg, row, tool_id, version, as_json)

    kept = _cached_package(target)
    if kept:
        return _install_file(cfg, kept, as_json, origin="cache")

    if not ok:
        err_out("catalogue unreachable and nothing cached")
        return 1
    err_out(f"no such entry: {target}")
    known = ", ".join(str(r.get("id")) for r in rows[:12])
    if known:
        err_out(f"known ids: {known}")
    return 2


def _install_download(cfg, row: dict, tool_id: str, version: str,
                      as_json: bool) -> int:
    url = catalog.asset_url(row)
    if not url:
        err_out("entry has no download asset")
        return 1
    folder = _cache_dir()
    with tempfile.TemporaryDirectory(prefix="scrinium_") as tmp:
        target_file = os.path.join(tmp, f"{tool_id}.tool")
        ok, message = catalog.download(row, target_file)
        if not ok:
            err_out(f"download failed: {message}")
            err_out("nothing cached for this tool, so it needs the network once")
            return 1
        keep = os.path.join(folder, f"{tool_id}-{version}.tool")
        if os.path.isfile(target_file):
            shutil.copyfile(target_file, keep)
        else:
            keep = target_file
        return _install_file(cfg, keep, as_json, origin="catalogue")


def _install_file(cfg, path: str, as_json: bool, origin: str) -> int:
    result = package.install(path, _tools_base())
    if not result.get("ok"):
        err_out(str(result.get("message") or "install failed"))
        return 1
    cfg = settings_mod.Settings.load()
    listed = cfg.tool_add(result.get("path") or "")
    if listed not in ("ok", "already_installed"):
        err_out(listed)
        return 1
    if listed == "ok":
        cfg.save()
        cfg.toggle_tool(str(result.get("id")), True)
        cfg.save()
    if as_json:
        out(json.dumps({"id": result.get("id"),
                        "version": result.get("version"),
                        "state": listed, "from": origin},
                       indent=2, ensure_ascii=False))
        return 0
    if listed == "already_installed":
        out(f"{result.get('id')} is already installed "
            f"({result.get('version')})")
        return 0
    out(f"installed {result.get('id')} {result.get('version')} "
        f"({origin}), enabled")
    return 0
