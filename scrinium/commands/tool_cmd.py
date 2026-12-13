"""`scrinium tool`: the commands one tool offers."""

from __future__ import annotations

import argparse
import json
from .. import runner
from .. import settings as settings_mod

from .output import err_out, out, table
from .shared import _one_line, _resolve_installed, _tool_id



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
