"""`scrinium commands`: the command list and the exit codes."""

from __future__ import annotations

import argparse
import json

from .output import out, table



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
