"""`scrinium catalog`: list, install, remove."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from . import parsers
from .. import catalog
from .. import package
from .. import settings as settings_mod

from ..i18n import t
from .output import _plural, err_out, out, table
from .shared import (_cache_dir, _cached_package, _catalog_rows,
                     _find_tool, _installed_version, _orphan_folder,
                     _resolve_installed, _rows, _size, _tool_id, _tools_base)



def catalog_main(argv: list[str]) -> int:
    p = parsers.parser(
        prog="scrinium catalog",
        description="Browse the catalogue, install and switch tools.",
        epilog="works offline: the last catalogue and every installed "
               "package are kept on disk.",
    )
    p.add_argument("action", nargs="?", default="list",
                   choices=("list", "install", "uninstall", "enable",
                            "disable", "desc", "update", "upgrade", "cache"))
    p.add_argument("words", nargs="*", help="tool id, or a filter")
    p.add_argument("--json", action="store_true", dest="as_json")
    p.add_argument("--purge", action="store_true",
                   help="with uninstall: delete the tool folder too")
    p.add_argument("--confirm", action="store_true",
                   help="with install: replace a tool that is already installed")
    args = p.parse_args(argv)

    cfg = settings_mod.Settings.load()

    if args.action == "cache":
        folder = _cache_dir()
        files = sorted(f for f in os.listdir(folder) if f.endswith(".tool"))
        if args.as_json:
            out(json.dumps(files, indent=2, ensure_ascii=False))
            return 0
        if not files:
            out(t("console.no_packages_cached"))
            return 0
        table([[t("table.head.package"), t("table.head.size")]] +
              [[f, _size(os.path.join(folder, f))] for f in files])
        return 0

    ok, message, rows = _catalog_rows(refresh=args.action == "update")
    if not ok:
        err_out(t("console.catalogue_unreachable", message=message))
        return 1

    managed = _rows(rows, cfg)

    if args.action == "update":
        if message == "cache":
            if args.as_json:
                out(json.dumps({"updated": False, "error": "offline",
                                "tools": len(managed)},
                               indent=2, ensure_ascii=False))
            else:
                err_out(t("console.catalogue_offline_old",
                        count=_plural(len(managed))))
            return 1
        if args.as_json:
            out(json.dumps(managed, indent=2, ensure_ascii=False))
            return 0
        out(t("console.catalogue_updated", count=_plural(len(managed))))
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
                out(t("console.catalog_filter_line", label=label,
                    ids=", ".join(picks) if picks else "-"))
            return 0
        if wanted not in ("all", "available"):
            err_out(t("console.bad_filter", value=wanted))
            return 2
        if args.as_json:
            out(json.dumps(managed, indent=2, ensure_ascii=False))
            return 0
        if message == "cache":
            err_out(t("console.catalogue_disk_copy"))
        if not managed:
            out(t("console.catalogue_empty"))
            return 0
        if wanted == "available":
            managed = [r for r in managed if not r["installed"]]
        if not managed:
            out(t("console.nothing_to_install"))
            return 0
        table([[t("table.head.id"), t("table.head.version"), t("table.head.state"), t("table.head.name")]] +
              [[r["id"], r["version"] or "-",
                "enabled" if r["enabled"] else
                ("disabled" if r["installed"] else "available"),
                r["name"] or "-"] for r in managed])
        return 0

    if args.action == "upgrade":
        if message != "online":
            if args.as_json:
                out(json.dumps({"updated": False, "error": "offline",
                                "tools": 0},
                               indent=2, ensure_ascii=False))
            else:
                err_out(t("console.catalogue_offline_old",
                          count=_plural(len(managed))))
            return 1
        wanted = args.words[0] if args.words else ""
        if wanted:
            hit = catalog.find(rows, wanted) or next(
                (r for r in rows if str(r.get("id")) == wanted), None)
            if hit is None:
                err_out(t("console.no_such_entry", target=wanted))
                return 2
            picks = [hit]
        else:
            picks = rows
        return _upgrade(cfg, picks, args.as_json)

    if not args.words:
        err_out(t("console.action_needs_id", action=args.action))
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
            err_out(t("console.no_such_entry", target=target))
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
        return _install(cfg, target, args.as_json, confirm=args.confirm)
    if args.action in ("enable", "disable"):
        entry = _resolve_installed(cfg, target)
        if entry is None:
            err_out(t("console.not_installed", id=target))
            err_out(t("console.install_first", id=target))
            return 2
        tool_id = _tool_id(entry)
        cfg.toggle_tool(tool_id, args.action == "enable")
        cfg.save()
        state = t("console.enabled" if args.action == "enable"
                          else "console.disabled")
        out(t("console.tool_state", id=tool_id, state=state))
        return 0

    if args.action == "uninstall":
        entry = _resolve_installed(cfg, target)
        row = catalog.find(rows, target)
        tool_id = _tool_id(entry) if entry else str((row or {}).get("id") or "")
        folder = (str(entry.get("path") or "") if entry
                  else _orphan_folder(target, rows))
        tool_id = tool_id or os.path.basename(folder)
        if not (entry or folder):
            err_out(t("console.not_installed", id=target))
            return 2

        plan = settings_mod.uninstall_tool(folder, tool_id, args.purge)
        deleted = settings_mod.apply_delete(plan, args.purge)
        if deleted:
            out(t("console.uninstalled_deleted", id=tool_id))
        else:
            out(t("console.uninstalled_kept", id=tool_id))
        return 0

    return 2


def _looks_like_path(target: str) -> bool:
    return (os.sep in target or "/" in target or "\\" in target
            or target.startswith("~"))


def _install(cfg, target: str, as_json: bool, confirm: bool = False) -> int:
    local = os.path.abspath(os.path.expanduser(target))
    if os.path.isfile(local):
        return _install_file(cfg, local, as_json, origin="file",
                             confirm=confirm)

    ok, message, rows = _catalog_rows()
    row = catalog.find(rows, target) if ok else None

    if row is not None:
        tool_id = str(row.get("id"))
        version = str(row.get("version") or "")
        if message != "online":
            cached = _cached_package(tool_id, version)
            if cached:
                return _install_file(cfg, cached, as_json, origin="cache",
                                     expected=tool_id, confirm=confirm)
        return _install_download(cfg, row, tool_id, version, as_json,
                                 confirm=confirm)

    kept = _cached_package(target)
    if kept:
        return _install_file(cfg, kept, as_json, origin="cache",
                             confirm=confirm)

    if not ok:
        err_out(t("console.catalogue_unreachable_empty"))
        return 1
    if _looks_like_path(target):
        if as_json:
            out(json.dumps({"error": "no_file", "path": local},
                           indent=2, ensure_ascii=False))
        else:
            err_out(t("console.no_such_file", target=local))
        return 2
    err_out(t("console.no_such_entry", target=target))
    known = ", ".join(str(r.get("id")) for r in rows[:12])
    if known:
        err_out(t("console.known_ids", ids=known))
    return 2


def _refuse(as_json: bool, code: str, ident: str, version: str) -> int:
    """Names the tool that would be overwritten and points at --confirm."""
    if as_json:
        out(json.dumps({"error": code, "id": ident, "version": version,
                        "replace": True},
                       indent=2, ensure_ascii=False))
    else:
        err_out(t("console.replace_needs_confirm", id=ident,
                  version=version))
    return 2


def _download_failed(message: str, as_json: bool) -> int:
    if as_json:
        out(json.dumps({"error": message}, indent=2, ensure_ascii=False))
    elif message == "checksum_mismatch":
        err_out(t("console.checksum_mismatch"))
    else:
        err_out(t("console.download_failed", message=message))
        err_out(t("console.needs_network_once"))
    return 1


def _upgrade(cfg, entries: list[dict], as_json: bool) -> int:
    """Installs the catalogue version over every older installed copy."""
    from contextlib import redirect_stdout
    from io import StringIO

    changed = []
    problems = []
    for row in entries:
        tool_id = str(row.get("id") or "")
        old = _installed_version(tool_id, cfg)
        new = str(row.get("version") or "")
        if not old or not new or old == new:
            continue
        quiet = StringIO()
        with redirect_stdout(quiet):
            code = _install_download(cfg, row, tool_id, new, True,
                                     confirm=True)
        if code == 0:
            changed.append({"id": tool_id, "old": old, "new": new})
            cfg = settings_mod.Settings.load()
        else:
            problems.append({"id": tool_id, "old": old, "new": new,
                             "code": code})
    if as_json:
        out(json.dumps({"updated": len(changed), "tools": changed,
                        "failed": problems}, indent=2, ensure_ascii=False))
    elif not changed and not problems:
        out(t("console.catalogue_up_to_date", count=_plural(len(entries))))
    else:
        for item in changed:
            out(t("console.tool_upgraded", id=item["id"],
                  old=item["old"], new=item["new"]))
    return 1 if problems else 0


def _install_download(cfg, row: dict, tool_id: str, version: str,
                      as_json: bool, confirm: bool = False) -> int:
    try:
        url = catalog.asset_url(row)
    except catalog.Error as exc:
        message = str(exc)
        if as_json:
            out(json.dumps({"error": message}, indent=2, ensure_ascii=False))
        elif message == "missing_asset":
            err_out(t("console.no_download_asset"))
        else:
            err_out(t("console.download_failed", message=message))
        return 1
    if not url:
        if as_json:
            out(json.dumps({"error": "missing_asset"}, indent=2, ensure_ascii=False))
        else:
            err_out(t("console.no_download_asset"))
        return 1
    if package.installed(_tools_base(), tool_id) and not confirm:
        return _refuse(as_json, "already_installed", tool_id, version)
    folder = _cache_dir()
    with tempfile.TemporaryDirectory(prefix="scrinium_") as tmp:
        target_file = os.path.join(tmp, f"{tool_id}.tool")
        ok, message = catalog.download(row, target_file)
        if not ok:
            return _download_failed(message, as_json)
        ok, _why, manifest = package.check(target_file)
        if ok and str(manifest.get("id", "")).strip() != tool_id:
            if as_json:
                out(json.dumps({"error": "id_mismatch", "expected": tool_id},
                               indent=2, ensure_ascii=False))
            else:
                err_out(t("console.id_mismatch", id=tool_id))
            return 1
        keep = os.path.join(folder, f"{tool_id}-{version}.tool")
        if os.path.isfile(target_file):
            shutil.copyfile(target_file, keep)
        else:
            keep = target_file
        return _install_file(cfg, keep, as_json, origin="catalogue",
                             expected=tool_id, confirm=confirm)


def _install_file(cfg, path: str, as_json: bool, origin: str,
                  expected: str = "", confirm: bool = False) -> int:
    ok, _message, manifest = package.check(path)
    if ok and expected and str(manifest.get("id", "")).strip() != expected:
        if as_json:
            out(json.dumps({"error": "id_mismatch", "expected": expected},
                           indent=2, ensure_ascii=False))
        else:
            err_out(t("console.id_mismatch", id=expected))
        return 1
    if ok:
        ident = str(manifest.get("id", "")).strip()
        if package.installed(_tools_base(), ident) and not confirm:
            return _refuse(as_json, "already_installed", ident,
                           str(manifest.get("version", "")))
    before = _installed_version(str(manifest.get("id", "")).strip()) if ok \
        else ""
    result = package.install(path, _tools_base())
    if not result.get("ok"):
        err_out(str(result.get("message") or t("console.install_failed")))
        return 1
    cfg = settings_mod.Settings.load()
    listed = cfg.tool_add(result.get("path") or "")
    if listed not in ("ok", "already_installed"):
        folder = result.get("path") or ""
        if folder and os.path.dirname(os.path.abspath(folder)) == \
                os.path.abspath(_tools_base()):
            shutil.rmtree(folder, ignore_errors=True)
        err_out(listed)
        return 1
    if listed == "ok":
        cfg.save()
        cfg.toggle_tool(str(result.get("id")), True)
        cfg.save()
    after = str(result.get("version") or "")
    replaced = bool(before)
    if as_json:
        out(json.dumps({"id": result.get("id"),
                        "version": after,
                        "previous": before,
                        "replaced": replaced,
                        "state": listed, "from": origin},
                       indent=2, ensure_ascii=False))
        return 0
    if replaced:
        out(t("console.replaced_tool", id=result.get("id"),
              old=before, new=after, origin=origin))
        return 0
    out(t("console.installed", id=result.get("id"),
              version=after, origin=origin))
    return 0
