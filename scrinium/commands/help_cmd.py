"""`scrinium commands`: the command list and the exit codes."""

from __future__ import annotations

import argparse
import json

from ..i18n import t
from .output import out, table


HELP = [
    ("run", "run [dry] [ID] [action=KEY] [key=value]", "help.run"),
    ("settings", "settings [key value | key=value] [--json]", "help.settings"),
    ("catalog", "catalog list [all|enabled|disabled|available] [--json]",
     "help.catalog_list"),
    ("catalog", "catalog install <ID | FILE.tool>", "help.catalog_install"),
    ("catalog", "catalog uninstall <ID> [--purge]", "help.catalog_uninstall"),
    ("catalog", "catalog enable|disable <ID>", "help.catalog_toggle"),
    ("catalog", "catalog desc <ID> [--json]", "help.catalog_desc"),
    ("catalog", "catalog update", "help.catalog_update"),
    ("catalog", "catalog cache", "help.catalog_cache"),
    ("tool", "tool <ID> [--json]", "help.tool_show"),
    ("tool", "tool <ID> key=value", "help.tool_set"),
    ("tool", "tool <ID> <command> [args]", "help.tool_call"),
    ("rules", "rules [list|add KIND VALUE [TARGET]|remove KIND VALUE]", "help.rules"),
    ("history", "history [--json]", "help.history"),
    ("undo", "undo <RUN ID>", "help.undo"),
    ("stats", "stats [--json]", "help.stats"),
    ("folder", "folder [open]", "help.folder"),
    ("path", "path", "help.path"),
    ("commands", "commands [--json]", "help.commands"),
]

EXIT = {"0": "exit.0", "1": "exit.1", "2": "exit.2", "130": "exit.130"}

NOTES = ["note.offline_cache", "note.json_only"]


def _rows() -> list[list[str]]:
    return [[usage, t(text_key)] for _name, usage, text_key in HELP]


def commands_main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="scrinium commands")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)
    if args.as_json:
        out(json.dumps({
            "commands": [{"name": n, "usage": "scrinium " + u, "purpose": t(k)}
                         for n, u, k in HELP],
            "exit": {code: t(k) for code, k in EXIT.items()},
            "notes": [t(k) for k in NOTES],
        }, indent=2, ensure_ascii=False))
        return 0
    table([[t("table.head.command"), t("table.head.what_it_does")]] + _rows())
    out()
    table([[t("table.head.exit"), t("table.head.meaning")]]
          + [[code, t(k)] for code, k in EXIT.items()], gap=4)
    return 0
