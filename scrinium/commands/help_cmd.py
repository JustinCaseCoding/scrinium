"""`scrinium help`: the command list, the exit codes, and one command in detail."""

from __future__ import annotations

import json

from ..i18n import t
from . import parsers
from .output import err_out, out, table


HELP = [
    ("run", "run [dry] [ID] [action=KEY] [key=value] [--force]", "help.run"),
    ("settings", "settings [key value | key=value] [--json]", "help.settings"),
    ("catalog", "catalog list [all|enabled|disabled|available] [--json]",
     "help.catalog_list"),
    ("catalog", "catalog install <ID | FILE.tool> [--confirm]", "help.catalog_install"),
    ("catalog", "catalog uninstall <ID> [--purge]", "help.catalog_uninstall"),
    ("catalog", "catalog enable|disable <ID>", "help.catalog_toggle"),
    ("catalog", "catalog desc <ID> [--json]", "help.catalog_desc"),
    ("catalog", "catalog update", "help.catalog_update"),
    ("catalog", "catalog upgrade [ID]", "help.catalog_upgrade"),
    ("catalog", "catalog cache", "help.catalog_cache"),
    ("tool", "tool <ID> [--json]", "help.tool_show"),
    ("tool", "tool <ID> key=value", "help.tool_set"),
    ("tool", "tool <ID> <command> [args]", "help.tool_call"),
    ("tools", "tools pack <FOLDER> [--out FILE] [--version V] [--json]",
     "help.tools_pack"),
    ("update", "update check [--json]", "help.update_check"),
    ("update", "update [--json]", "help.update"),
    ("window", "window", "help.window"),
    ("path", "path", "help.path"),
    ("commands", "commands [--json]", "help.commands"),
    ("help", "help [COMMAND]", "help.help"),
]

EXIT = {"0": "exit.0", "1": "exit.1", "2": "exit.2", "130": "exit.130"}

NOTES = ["note.offline_cache", "note.json_only"]


def _rows(only: str | None = None) -> list[list[str]]:
    return [["scrinium " + usage, t(text_key)]
            for name, usage, text_key in HELP
            if only is None or name == only]


def show_help(only: str | None = None) -> None:
    table([[t("table.head.command"), t("table.head.what_it_does")]] + _rows(only))
    if only is None:
        out()
        table([[t("table.head.exit"), t("table.head.meaning")]]
              + [[code, t(k)] for code, k in EXIT.items()], gap=4)
        out()
        out(t("help.more"))


def help_main(argv: list[str]) -> int:
    p = parsers.parser("scrinium help", description=t("help.description"))
    p.add_argument("words", nargs="*", metavar="COMMAND")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    words = [w for w in args.words if w not in ("show", "all")]
    only = words[0] if words else None
    names = {name for name, _usage, _key in HELP}
    if only is not None and only not in names:
        err_out(t("console.unknown_command", name=only))
        err_out(t("console.command_hint"))
        return 2

    if args.as_json:
        out(json.dumps({
            "commands": [{"name": n, "usage": "scrinium " + u, "purpose": t(k)}
                         for n, u, k in HELP if only is None or n == only],
            "exit": {code: t(k) for code, k in EXIT.items()},
            "notes": [t(k) for k in NOTES],
        }, indent=2, ensure_ascii=False))
        return 0

    show_help(only)
    return 0
