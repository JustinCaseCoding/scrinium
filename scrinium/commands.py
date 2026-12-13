"""Console subcommands for settings, rules, tools and the catalogue."""

from __future__ import annotations

import argparse
import json
import os
import tempfile

from . import catalog
from . import categories as cat_mod
from . import package
from . import settings as settings_mod

NAMES = ("config", "rules", "tools", "catalog", "tool")

EDITABLE = {
    "language": str,
    "downloads_folder": str,
    "downloads_interval": int,
    "downloads_on_new_files": bool,
    "downloads_min_age": int,
    "downloads_auto_apply": bool,
}

OWN_COMMAND = {
    "rules": "scrinium rules",
    "own_tools": "scrinium tools install",
    "tools_enabled": "scrinium tools enable",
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
        "config": config_main,
        "rules": rules_main,
        "tools": tools_main,
        "catalog": catalog_main,
        "tool": tool_main,
    }[argv[0]]
    return handler(argv[1:])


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
    return str(value)


def _summary(cfg) -> dict:
    return {
        "language": cfg.language,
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
    for key in EDITABLE:
        value = data[key]
        out(f"  {key:<22} {'' if value is None else value}")
    out(f"  {'rules':<22} {len(data['rules'])}")
    out(f"  {'tools':<22} {len(data['tools'])}")
    out(f"  {'file':<22} {settings_mod.config_path()}")


def config_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium config",
        description="Show settings or change single fields.",
    )
    p.add_argument("action", nargs="?", default="show",
                   choices=("show", "set", "path"))
    p.add_argument("values", nargs="*", metavar="KEY=VALUE")
    p.add_argument("--json", action="store_true", dest="as_json",
                   help="machine readable output")
    args = p.parse_args(argv)

    if args.action == "path":
        out(settings_mod.config_path())
        return 0

    cfg = settings_mod.Settings.load()
    if args.action == "set":
        if not args.values:
            err_out("set needs at least one KEY=VALUE")
            return 2
        for pair in args.values:
            key, sep, value = pair.partition("=")
            key = key.strip()
            if not sep or not key:
                err_out(f"expected KEY=VALUE: {pair}")
                return 2
            if key in OWN_COMMAND:
                err_out(f"{key} has its own command: {OWN_COMMAND[key]}")
                return 2
            kind = EDITABLE.get(key)
            if kind is None:
                err_out(f"unknown field: {key}")
                err_out("fields: " + ", ".join(sorted(EDITABLE)))
                return 2
            try:
                setattr(cfg, key, _coerce(kind, value))
            except ValueError:
                err_out(f"{key} expects a {kind.__name__}: {value}")
                return 2
        cfg.save()
        cfg = settings_mod.Settings.load()

    if args.as_json:
        out(json.dumps(_summary(cfg), indent=2, ensure_ascii=False))
        return 0
    _print_settings(cfg)
    return 0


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
        for key in _valid_targets():
            if key == "!skip":
                out(f"  {key:<16} leave the file alone")
            else:
                out(f"  {key:<16} {cat_mod.label(key, 'en')}")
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

    if args.action == "remove":
        if len(args.words) != 2:
            err_out("remove needs KIND VALUE")
            return 2
        if not cfg.rule_remove(args.words[0], args.words[1]):
            err_out(f"no such rule: {' '.join(args.words)}")
            code = 2
        else:
            cfg.save()

    cfg = settings_mod.Settings.load()
    if args.as_json:
        out(json.dumps(list(cfg.rules), indent=2, ensure_ascii=False))
        return code
    if not cfg.rules:
        out("no rules")
        return code
    for rule in cfg.rules:
        out(f"  {rule.get('kind', ''):<8} {rule.get('value', ''):<24} "
            f"{rule.get('target', '')}")
    return code


def _tools_base() -> str:
    return os.path.join(settings_mod.config_dir(), "tools")


def _own_version(source: str) -> str:
    try:
        with open(os.path.join(source, "tool.json"), encoding="utf-8") as fh:
            return str(json.load(fh).get("version") or "1.0.0")
    except (OSError, ValueError):
        return "1.0.0"


def tools_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium tools",
        description="List, install, remove, enable or disable tools.",
    )
    p.add_argument("action", nargs="?", default="list",
                   choices=("list", "install", "pack", "remove",
                            "enable", "disable"))
    p.add_argument("target", nargs="?",
                   help="package path for install, folder for pack, "
                        "tool id otherwise")
    p.add_argument("--out", help="with pack: where to write the .tool file")
    p.add_argument("--version",
                   help="with pack: version written into the manifest "
                        "(default: the one in tool.json)")
    p.add_argument("--purge", action="store_true",
                   help="with remove: also delete the tool folder")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    cfg = settings_mod.Settings.load()

    if args.action == "pack":
        if not args.target:
            err_out("pack needs a tool folder")
            return 2
        source = os.path.abspath(os.path.expanduser(args.target))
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

    if args.action == "list":
        rows = _summary(cfg)["tools"]
        if args.as_json:
            out(json.dumps(rows, indent=2, ensure_ascii=False))
            return 0
        if not rows:
            out("no tools installed")
            return 0
        for row in rows:
            state = "on " if row["enabled"] else "off"
            out(f"  {state}  {row['id']:<20} {row['name']:<28} {row['source']}")
        return 0

    if not args.target:
        err_out(f"{args.action} needs a target")
        return 2

    if args.action == "install":
        path = os.path.abspath(os.path.expanduser(args.target))
        if not os.path.isfile(path):
            err_out(f"no such package: {path}")
            return 2
        result = package.install(path, _tools_base())
        if not result.get("ok"):
            err_out(str(result.get("message") or "install failed"))
            return 1
        where = result.get("path") or ""
        message = cfg.tool_add(where)
        if message not in ("ok", "already_installed"):
            err_out(message)
            return 1
        cfg.save()
        out(f"installed {result.get('id')} {result.get('version')}")
        return 0

    entry = _find_tool(cfg, args.target)
    if entry is None:
        err_out(f"no such tool: {args.target}")
        return 2
    tool_id = _tool_id(entry)

    if args.action == "remove":
        where = str(entry.get("path") or "")
        cfg.tool_remove(where)
        cfg.save()
        if args.purge and where and os.path.isdir(where):
            import shutil

            shutil.rmtree(where, ignore_errors=True)
            out(f"removed {tool_id} and {where}")
        else:
            out(f"removed {tool_id} from the list, files kept")
        return 0

    if args.action in ("enable", "disable"):
        cfg.toggle_tool(tool_id, args.action == "enable")
        cfg.save()
        out(f"{tool_id} {'enabled' if args.action == 'enable' else 'disabled'}")
        return 0

    return 2


def _find_tool(cfg, target: str):
    wanted = target.strip().lower()
    for entry in cfg.own_tools:
        if _tool_id(entry).lower() == wanted:
            return entry
        if os.path.basename(str(entry.get("path") or "")).lower() == wanted:
            return entry
    return None


def catalog_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium catalog",
        description="Browse the catalogue or install a tool from it.",
    )
    p.add_argument("action", nargs="?", default="list", choices=("list", "install"))
    p.add_argument("target", nargs="?", help="catalogue id to install")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    ok, message, rows = catalog.load()
    if not ok:
        err_out(f"catalogue unreachable: {message}")
        return 1

    cfg = settings_mod.Settings.load()
    present = {_tool_id(entry) for entry in cfg.own_tools}

    if args.action == "list":
        if args.as_json:
            out(json.dumps(rows, indent=2, ensure_ascii=False))
            return 0
        if not rows:
            out("catalogue is empty")
            return 0
        for row in rows:
            mark = "*" if row.get("id") in present else " "
            out(f" {mark} {row.get('id', ''):<20} {row.get('version', ''):<8} "
                f"{row.get('name', '')}")
        return 0

    if not args.target:
        err_out("install needs a catalogue id")
        return 2
    row = next((r for r in rows if str(r.get("id")) == args.target), None)
    if row is None:
        err_out(f"no such entry: {args.target}")
        return 2

    url = catalog.asset_url(row)
    if not url:
        err_out("entry has no download asset")
        return 1

    with tempfile.TemporaryDirectory(prefix="scrinium_") as tmp:
        target = os.path.join(tmp, f"{row.get('id')}.tool")
        ok, message = catalog.download(row, target)
        if not ok:
            err_out(f"download failed: {message}")
            return 1
        result = package.install(target, _tools_base())

    if not result.get("ok"):
        err_out(str(result.get("message") or "install failed"))
        return 1
    cfg = settings_mod.Settings.load()
    listed = cfg.tool_add(result.get("path") or "")
    if listed not in ("ok", "already_installed"):
        err_out(listed)
        return 1
    cfg.save()
    out(f"installed {result.get('id')} {result.get('version')} from {url}")
    return 0


def tool_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(
        prog="scrinium tool",
        description="Call one installed tool from the console.",
    )
    p.add_argument("target", help="tool id")
    p.add_argument("action", nargs="?", default="check",
                   help="any function of the tool, usually check, start, "
                        "preview, history or undo")
    p.add_argument("--json", action="store_true", dest="as_json")
    p.add_argument("args", nargs=argparse.REMAINDER,
                   help="extra arguments passed to the tool")
    opts = p.parse_args(argv)

    from . import runner

    tool = runner.load(opts.target)
    if tool is None:
        err_out(f"no such tool: {opts.target}")
        return 2
    result = runner.call(tool, opts.action, opts.args)
    if opts.as_json:
        out(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    else:
        out(runner.describe(result))
    return 0 if result.get("ok", True) else 1
