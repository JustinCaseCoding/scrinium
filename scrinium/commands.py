"""Console subcommands: run tools, change settings, browse the catalogue."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import tempfile

from . import catalog
from . import categories as cat_mod
from . import package
from . import runner
from . import settings as settings_mod

NAMES = ("run", "settings", "catalog", "tool", "rules", "tools",
         "config", "history", "undo", "stats", "folder", "path",
         "commands")

EDITABLE = {
    "language": str,
    "theme": str,
    "downloads_folder": str,
    "downloads_interval": int,
    "downloads_on_new_files": bool,
    "downloads_min_age": int,
    "downloads_auto_apply": bool,
}

THEMES = ("system", "dark", "light")

OWN_COMMAND = {
    "rules": "scrinium rules",
    "own_tools": "scrinium catalog install",
    "tools_enabled": "scrinium catalog enable",
}

TRUE_WORDS = ("1", "true", "on", "yes")
FALSE_WORDS = ("0", "false", "off", "no")


def out(text: str = "") -> None:
    from .cli import out as _out

    _out(text)


def err_out(text: str = "") -> None:
    from .cli import err_out as _err

    _err(text)


def dispatch(argv: list[str]) -> int:
    handler = {
        "run": run_main,
        "settings": settings_main,
        "config": config_main,
        "catalog": catalog_main,
        "tool": tool_main,
        "rules": rules_main,
        "tools": tools_main,
        "history": _flag("--history"),
        "stats": _flag("--stats"),
        "undo": _undo,
        "folder": _folder,
        "path": _path,
        "commands": commands_main,
    }[argv[0]]
    return handler(argv[1:])


def _flag(name: str):
    def handler(argv: list[str]) -> int:
        from .cli import main as cli_main

        return cli_main([name] + list(argv))

    return handler


def _undo(argv: list[str]) -> int:
    if len(argv) != 1:
        err_out("undo needs a run id")
        return 2
    from .cli import main as cli_main

    return cli_main(["--undo", argv[0]])


def _path(argv: list[str]) -> int:
    out(settings_mod.config_path())
    return 0


def _folder(argv: list[str]) -> int:
    cfg = settings_mod.Settings.load()
    where = str(cfg.downloads_folder or "").strip()
    if not where or not os.path.isdir(where):
        err_out(f"no downloads folder: {where or '?'}")
        return 2
    out(where)
    if argv and argv[0] in ("open", "--open"):
        import subprocess

        try:
            subprocess.Popen(["xdg-open", where], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError as exc:
            err_out(f"cannot open the folder: {exc}")
            return 1
    return 0


def table(rows: list[list[str]], gap: int = 2) -> None:
    """Print rows with every column left aligned to the same width."""
    if not rows:
        return
    widths = [0] * max(len(r) for r in rows)
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    for row in rows:
        cells = [str(c).ljust(widths[i]) for i, c in enumerate(row)]
        out(("  " + (" " * gap).join(cells)).rstrip())


def _coerce(kind, value: str):
    if kind is int:
        return int(str(value).strip())
    if kind is bool:
        word = str(value).strip().lower()
        if word in TRUE_WORDS:
            return True
        if word in FALSE_WORDS:
            return False
        raise ValueError(value)
    return str(value).strip()


def _summary(cfg) -> dict:
    return {
        "language": cfg.language,
        "theme": cfg.theme,
        "downloads_folder": cfg.downloads_folder,
        "downloads_interval": cfg.downloads_interval,
        "downloads_on_new_files": cfg.downloads_on_new_files,
        "downloads_min_age": cfg.downloads_min_age,
        "downloads_auto_apply": cfg.downloads_auto_apply,
        "rules": list(cfg.rules),
        "tools": [
            {
                "id": _tool_id(entry),
                "name": entry.get("name", ""),
                "source": entry.get("source", "user"),
                "enabled": cfg.tool_is_enabled(_tool_id(entry)),
                "path": entry.get("path", ""),
            }
            for entry in cfg.own_tools
        ],
    }


def _tool_id(entry: dict) -> str:
    name = str(entry.get("name") or "").strip()
    if name:
        return name
    return os.path.basename(str(entry.get("path") or ""))


def _print_settings(cfg) -> None:
    data = _summary(cfg)
    rows = [[key, "" if data[key] is None else data[key]] for key in EDITABLE]
    rows.append(["rules", len(data["rules"])])
    rows.append(["tools", len(data["tools"])])
    table([["SETTING", "VALUE"]] + rows, gap=4)
    out()
    out(f"file  {settings_mod.config_path()}")


def settings_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium settings",
        description="Show or change settings without the window.",
        epilog="short forms: lang, theme, folder, min-age, auto",
    )
    p.add_argument("words", nargs="*", metavar="FIELD=VALUE")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    cfg = settings_mod.Settings.load()
    words = list(args.words)

    if words and words[0] in ("show", "list"):
        words = words[1:]

    changed = False
    if words:
        pairs = []
        i = 0
        while i < len(words):
            word = words[i]
            if "=" in word:
                pairs.append(word)
                i += 1
                continue
            key = _FIELD_ALIAS.get(word, word)
            if key not in EDITABLE:
                err_out(f"unknown setting: {word}")
                err_out("settings: " + ", ".join(EDITABLE))
                return 2
            if i + 1 >= len(words):
                err_out(f"{word} needs a value: {word} <value>")
                return 2
            pairs.append(f"{key}={words[i + 1]}")
            i += 2
        for pair in pairs:
            key, sep, value = pair.partition("=")
            key = _FIELD_ALIAS.get(key.strip(), key.strip())
            if not sep or not key:
                err_out(f"expected FIELD=VALUE: {pair}")
                return 2
            if key in OWN_COMMAND:
                err_out(f"{key} has its own command: {OWN_COMMAND[key]}")
                return 2
            kind = EDITABLE.get(key)
            if kind is None:
                err_out(f"unknown setting: {key}")
                err_out("settings: " + ", ".join(EDITABLE))
                return 2
            if key == "theme" and value.strip().lower() not in THEMES:
                err_out(f"theme is {' or '.join(THEMES)}, not {value}")
                return 2
            if key == "language" and value.strip().lower() not in ("de", "en"):
                err_out(f"language is de or en, not {value}")
                return 2
            try:
                setattr(cfg, key, _coerce(kind, value))
            except ValueError:
                err_out(f"{key} expects a {kind.__name__}: {value}")
                return 2
            changed = True
        if changed:
            cfg.save()
            cfg = settings_mod.Settings.load()

    if args.as_json:
        out(json.dumps(_summary(cfg), indent=2, ensure_ascii=False))
        return 0
    _print_settings(cfg)
    return 0


_FIELD_ALIAS = {
    "lang": "language",
    "folder": "downloads_folder",
    "min-age": "downloads_min_age",
    "min_age": "downloads_min_age",
    "interval": "downloads_interval",
    "auto": "downloads_auto_apply",
    "on-new": "downloads_on_new_files",
}


def config_main(argv: list[str]) -> int:
    """Old name for settings, kept so scripts do not break."""
    words = list(argv)
    if words and words[0] == "path":
        out(settings_mod.config_path())
        return 0
    if words and words[0] in ("show", "set"):
        words = words[1:]
    return settings_main(words)


def _valid_targets() -> list[str]:
    return [cat.key for cat in cat_mod.CATEGORIES] + ["!skip"]


def rules_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium rules",
        description="List, add or remove sorting rules.",
    )
    p.add_argument("action", nargs="?", default="list",
                   choices=("list", "add", "remove", "targets"))
    p.add_argument("words", nargs="*", help="kind, value and target")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    if args.action == "targets":
        rows = []
        for key in _valid_targets():
            note = "leave the file alone" if key == "!skip" \
                else cat_mod.label(key, "en")
            rows.append([key, note])
        table(rows)
        return 0

    cfg = settings_mod.Settings.load()
    code = 0

    if args.action == "add":
        if len(args.words) not in (2, 3):
            err_out("add needs KIND VALUE [TARGET]")
            return 2
        kind, value = args.words[0], args.words[1]
        target = args.words[2] if len(args.words) == 3 else ""
        if kind not in ("ext", "pattern"):
            err_out(f"kind is ext or pattern, not {kind}")
            return 2
        if target and target not in _valid_targets():
            err_out(f"unknown target: {target}")
            err_out("targets: " + ", ".join(_valid_targets()))
            return 2
        rule = cfg.rule_add(kind, value, target)
        if rule is None:
            err_out(f"bad rule: {kind} {value} {target}")
            return 2
        cfg.save()
        out(f"added {kind} {value} -> {target or 'default'}")

    if args.action == "remove":
        if len(args.words) != 2:
            err_out("remove needs KIND VALUE")
            return 2
        if not cfg.rule_remove(args.words[0], args.words[1]):
            err_out(f"no such rule: {' '.join(args.words)}")
            code = 2
        else:
            cfg.save()
            out(f"removed {args.words[0]} {args.words[1]}")

    if args.action in ("add", "remove") and not args.as_json:
        return code
    cfg = settings_mod.Settings.load()
    if args.as_json:
        out(json.dumps(list(cfg.rules), indent=2, ensure_ascii=False))
        return code
    if not cfg.rules:
        out("no rules")
        return code
    rows = [[r.get("kind", ""), r.get("value", ""), r.get("target", "")]
            for r in cfg.rules]
    table([["KIND", "VALUE", "GOES TO"]] + rows)
    return code


def _tools_base() -> str:
    return os.path.join(settings_mod.config_dir(), "tools")


def _cache_dir() -> str:
    path = os.path.join(settings_mod.config_dir(), "cache")
    os.makedirs(path, exist_ok=True)
    return path


def _own_version(source: str) -> str:
    try:
        with open(os.path.join(source, "tool.json"), encoding="utf-8") as fh:
            return str(json.load(fh).get("version") or "1.0.0")
    except (OSError, ValueError):
        return "1.0.0"


def tools_main(argv: list[str]) -> int:
    """Old name for catalog, kept so scripts do not break."""
    if argv and argv[0] in ("remove", "enable", "disable", "install"):
        rename = {"remove": "uninstall"}
        return catalog_main([rename.get(argv[0], argv[0])] + list(argv[1:]))
    if argv and argv[0] == "pack":
        p = argparse.ArgumentParser(prog="scrinium tools pack")
        p.add_argument("folder")
        p.add_argument("--out")
        p.add_argument("--version")
        p.add_argument("--json", action="store_true", dest="as_json")
        args = p.parse_args(argv[1:])
        source = os.path.abspath(os.path.expanduser(args.folder))
        if not os.path.isdir(source):
            err_out(f"no such folder: {source}")
            return 2
        name = os.path.basename(source.rstrip(os.sep)).lstrip("_")
        target_file = args.out or os.path.join(os.getcwd(), f"{name}.tool")
        written = package.pack(source, target_file,
                               args.version or _own_version(source))
        ok, message, manifest = package.check(written)
        if not ok:
            err_out(f"packed file is broken: {message}")
            return 1
        if args.as_json:
            out(json.dumps({"path": written, "manifest": manifest},
                           indent=2, ensure_ascii=False))
        else:
            out(f"packed {manifest.get('id')} {manifest.get('version')} "
                f"to {written}")
        return 0
    if not argv or argv[0] == "list":
        return catalog_main(["list"] + list(argv[1:]))
    err_out(f"tools {argv[0]}: use scrinium catalog instead")
    return 2


def _resolve_installed(cfg, target: str, rows=None):
    """An installed tool, named by id or by its repo name."""
    entry = _find_tool(cfg, target)
    if entry is not None:
        return entry
    if rows is None:
        ok, _message, loaded = _catalog_rows()
        if not ok:
            return None
        rows = loaded
    row = catalog.find(rows, target)
    return _find_tool(cfg, str(row.get("id"))) if row else None


def _find_tool(cfg, target: str):
    wanted = str(target or "").strip().lower()
    for entry in cfg.own_tools:
        if _tool_id(entry).lower() == wanted:
            return entry
        if os.path.basename(str(entry.get("path") or "")).lower() == wanted:
            return entry
    return None


def _rows(rows: list[dict], cfg) -> list[dict]:
    """Catalogue entries merged with what is installed right now."""
    present = {_tool_id(entry): entry for entry in cfg.own_tools}
    result = []
    seen = set()
    for row in rows:
        tool_id = str(row.get("id") or "")
        seen.add(tool_id)
        entry = present.get(tool_id)
        result.append({
            "id": tool_id,
            "version": str(row.get("version") or ""),
            "name": str(row.get("name") or ""),
            "installed": entry is not None,
            "enabled": bool(entry) and cfg.tool_is_enabled(tool_id),
            "local": bool(entry),
        })
    for tool_id, entry in present.items():
        if tool_id in seen:
            continue
        result.append({
            "id": tool_id,
            "version": _own_version(str(entry.get("path") or "")),
            "name": str(entry.get("name") or ""),
            "installed": True,
            "enabled": cfg.tool_is_enabled(tool_id),
            "local": True,
        })
    return result


def _plural(count: int) -> str:
    return f"{count} tool" if count == 1 else f"{count} tools"


def _saved_rows(path: str) -> list[dict] | None:
    """The catalogue copy kept on disk, when it is readable."""
    try:
        with open(path, encoding="utf-8") as fh:
            saved = json.load(fh)
    except (OSError, ValueError):
        return None
    rows = saved.get("tools") if isinstance(saved, dict) else saved
    return rows if isinstance(rows, list) else None


def _catalog_rows(refresh: bool = False) -> tuple[bool, str, list[dict]]:
    """Read the catalogue, from the local copy first so it works offline."""
    path = os.path.join(_cache_dir(), "catalog.json")
    if not refresh:
        saved = _saved_rows(path)
        if saved is not None:
            return True, "disk", saved
    try:
        ok, message, rows = catalog.load()
    except Exception as exc:  # noqa: BLE001 - offline is a normal state
        ok, message, rows = False, str(exc), []
    if not ok:
        saved = _saved_rows(path)
        if saved is not None:
            return True, "cache", saved
        return False, message, []
    try:
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"tools": rows}, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    except OSError:
        pass
    return True, "online", rows


def _cached_package(tool_id: str, version: str = "") -> str:
    """A package kept on disk, so installing works without the network."""
    if not tool_id:
        return ""
    folder = _cache_dir()
    names = [f"{tool_id}-{version}.tool", f"{tool_id}.tool"] if version \
        else [f"{tool_id}.tool"]
    for name in names:
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return path
    for name in sorted(os.listdir(folder)):
        if name.endswith(".tool") and name.rsplit("-", 1)[0] == tool_id:
            return os.path.join(folder, name)
    return ""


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


def _size(path: str) -> str:
    try:
        return f"{os.path.getsize(path) / 1024:.0f} KiB"
    except OSError:
        return ""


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


def run_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium run",
        description="Run one tool or every enabled tool.",
        epilog="run dry            show what every enabled tool would do\n"
               "        run scr_downloads  run one tool\n"
               "        run dry scr_downloads  preview one tool",
    )
    p.add_argument("words", nargs="*", metavar="[dry] [ID] [action=KEY]")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    dry = False
    tool_id = ""
    pairs: dict = {}
    for word in args.words:
        word = str(word)
        if word in ("dry", "--dry", "--dry-run"):
            dry = True
            continue
        if "=" in word:
            key, _sep, raw = word.partition("=")
            pairs[key.strip()] = raw
            continue
        if tool_id:
            err_out(f"one tool at a time: {tool_id} and {word}")
            return 2
        tool_id = word

    cfg = settings_mod.Settings.load()

    if tool_id:
        entry = _resolve_installed(cfg, tool_id)
        if entry is None:
            err_out(f"not installed: {tool_id}")
            return 2
        picks = [entry]
    else:
        picks = [e for e in cfg.own_tools if cfg.tool_is_enabled(_tool_id(e))]
        if not picks:
            err_out("no enabled tools")
            err_out("see: scrinium catalog list")
            return 1

    plan = []
    problems = []
    for entry in picks:
        name = _tool_id(entry)
        tool = runner.load(name)
        if tool is None:
            problems.append({"id": name, "error": "tool folder is gone"})
            continue
        pending = dict(pairs)
        action, call_args = "start", []
        if "action" in pending:
            action, call_args = "run_action", [str(pending.pop("action"))]
        elif dry and runner.supports(tool, "preview"):
            action = "preview"
        if not runner.supports(tool, action):
            problems.append({"id": name, "error": f"tool has no {action}()"})
            continue
        schema = runner.declared_settings(tool)
        kwargs = {}
        if runner.takes_kwargs(tool, action):
            kwargs = {k: v for k, v in runner.read_settings(tool, name).items()
                      if k in schema}
            kwargs.update({k: pending.pop(k) for k in list(pending)
                           if k in schema})
        if pending:
            problems.append({"id": name,
                             "error": "unknown setting: "
                                      + ", ".join(sorted(pending))})
            continue
        plan.append((name, tool, action, call_args, kwargs))

    if problems:
        if args.as_json:
            out(json.dumps({"dry": dry, "error": "bad_request",
                            "problems": problems},
                           indent=2, ensure_ascii=False))
        else:
            for item in problems:
                err_out(f"  {item['id']}: {item['error']}")
        return 2

    results = []
    code = 0
    if not args.as_json:
        head = "Dry run - nothing is changed" if dry else "Run"
        out(f"{head}: {len(plan)} tool" + ("" if len(plan) == 1 else "s"))
        out()

    for name, tool, action, call_args, kwargs in plan:
        result = runner.call(tool, action, call_args, kwargs, dry=dry)
        good = bool(result.get("ok"))
        text = _one_line(runner.describe(result))
        pairs_out = [{"label": label, "key": key}
                     for label, key in runner.actions(result)]
        results.append({"id": name, "action": action, "ok": good,
                        "text": text, "actions": pairs_out})
        if not good and code == 0:
            code = 1
        if not args.as_json:
            out(f"  {name:<20} {'ok' if good else 'failed':<8} {text}")
            for item in pairs_out:
                out(f"  {'':<20} {'':<8} [{item['key']}] {item['label']}")

    if args.as_json:
        out(json.dumps({"dry": dry, "tools": results},
                       indent=2, ensure_ascii=False))
    return code


def _one_line(text: str) -> str:
    return " ".join(str(text).split())


def tool_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium tool",
        description="Change what one tool does, without running it.",
        epilog="scrinium tool scr_downloads            show settings\n"
               "scrinium tool <id> file='.zip'  set one\n"
               "run a tool with: scrinium run <id>",
    )
    p.add_argument("target", help="tool id")
    p.add_argument("words", nargs="*", metavar="[KEY=VALUE | COMMAND]")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    cfg = settings_mod.Settings.load()
    entry = _resolve_installed(cfg, args.target)
    if entry is None:
        err_out(f"not installed: {args.target}")
        return 2
    tool_id = _tool_id(entry)
    tool = runner.load(tool_id)
    if tool is None:
        err_out(f"{tool_id} did not load: {getattr(tool, 'error', '')}")
        return 1

    pairs, words = runner.parse_words(args.words)

    if not pairs and not words:
        return _show_tool(tool_id, tool, args.as_json)

    if words:
        name = words[0]
        own = runner.commands(tool)
        if name not in own:
            err_out(f"{tool_id} has no command {name}()")
            if own:
                err_out("commands: " + ", ".join(sorted(own)))
            err_out("to run the tool: scrinium run " + tool_id)
            return 2
        fn, helper = own[name]
        result = runner.call(tool, name, words[1:], pairs)
        if args.as_json:
            out(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        else:
            out(f"{tool_id} {name}: {_one_line(runner.describe(result))}")
        return 0 if result.get("ok") else 1

    written = runner.write_settings(tool, tool_id, pairs)
    if not written.get("ok"):
        err_out(str(written.get("error")))
        if written.get("known"):
            err_out("settings: " + ", ".join(written["known"]))
        return 2
    for key in sorted(pairs):
        out(f"  {key:<16} {written['values'].get(key)}")
    return 0


def _show_tool(tool_id: str, tool, as_json: bool) -> int:
    schema = runner.declared_settings(tool)
    values = runner.read_settings(tool, tool_id)
    own = runner.commands(tool)

    if as_json:
        out(json.dumps({
            "id": tool_id,
            "settings": {k: {"value": values.get(k), "type": v[0].__name__,
                             "help": v[2]} for k, v in schema.items()},
            "commands": {k: v[1] for k, v in own.items()},
        }, indent=2, ensure_ascii=False))
        return 0

    out(f"{tool_id}")
    out()
    if schema:
        rows = [[str(key), str(values.get(key)), entry[0].__name__,
                 entry[2] or ""] for key, entry in sorted(schema.items())]
        table([["SETTING", "VALUE", "TYPE", "WHAT IT DOES"]] + rows)
    else:
        out("no settings - this tool needs none")
    out()
    if own:
        table([["COMMAND", "WHAT IT DOES"]] +
              [[name, spec[1] or "-"] for name, spec in sorted(own.items())])
    else:
        out(f"no own commands - start it with: scrinium run {tool_id}")
    out()
    out(f"file  {runner.settings_path(tool_id)}")
    return 0


HELP = [
    ("run", "run [dry] [ID] [action=KEY] [key=value]",
     "run one tool or every enabled tool; dry shows a preview"),
    ("settings", "settings [key value | key=value] [--json]",
     "show or change language, theme, folder, interval, min age"),
    ("catalog", "catalog list [all|enabled|disabled|available] [--json]",
     "list the catalogue merged with what is installed"),
    ("catalog", "catalog install <ID | FILE.tool>", "install a tool"),
    ("catalog", "catalog uninstall <ID> [--purge]", "remove a tool"),
    ("catalog", "catalog enable|disable <ID>", "switch a tool on or off"),
    ("catalog", "catalog desc <ID> [--json]", "one entry in detail"),
    ("catalog", "catalog update", "refresh the catalogue from the network"),
    ("catalog", "catalog cache", "list packages kept for offline installs"),
    ("tool", "tool <ID> [--json]", "show the settings a tool declares"),
    ("tool", "tool <ID> key=value", "change one setting, do not run"),
    ("tool", "tool <ID> <command> [args]", "call a command the tool declares"),
    ("rules", "rules [list|add KIND VALUE [TARGET]|remove KIND VALUE]",
     "sorting rules, targets lists the folders"),
    ("history", "history [--json]", "finished runs"),
    ("undo", "undo <RUN ID>", "put back what one run moved"),
    ("stats", "stats [--json]", "counters"),
    ("folder", "folder [open]", "where the downloads folder is"),
    ("path", "path", "config file location"),
    ("commands", "commands [--json]", "this list, for scripts and agents"),
]

EXIT = {"0": "ok", "1": "runtime or tool error",
        "2": "bad usage or unknown name", "130": "interrupted"}


def commands_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="scrinium commands")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)
    if args.as_json:
        out(json.dumps({
            "commands": [{"name": n, "usage": "scrinium " + u, "purpose": d}
                         for n, u, d in HELP],
            "exit": EXIT,
            "notes": ["offline: catalogue and packages are cached",
                      "every command takes --json and prints nothing else"],
        }, indent=2, ensure_ascii=False))
        return 0
    table([["COMMAND", "WHAT IT DOES"]] + [[u, d] for _n, u, d in HELP])
    out()
    table([["EXIT", "MEANING"]] + [[k, v] for k, v in EXIT.items()], gap=4)
    return 0
