"""`scrinium tool`: the commands one tool offers."""

from __future__ import annotations

import json
import os
from . import parsers
from .. import runner
from .. import settings as settings_mod

from ..i18n import t
from .output import err_out, out, table
from .shared import _one_line, _resolve_installed, _tool_id



def tool_main(argv: list[str]) -> int:
    p = parsers.parser(
        prog="scrinium tool",
        description="Change what one tool does, without running it.",
        epilog="scrinium tool <id>                    show settings\n"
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
        err_out(t("console.not_installed", id=args.target))
        return 2
    tool_id = _tool_id(entry)
    tool = runner.load(tool_id)
    if tool is None:
        err_out(t("console.tool_did_not_load", id=tool_id))
        return 1

    schema = runner.declared_settings(tool)
    pairs, words, bad = runner.parse_words(args.words, schema)
    if bad:
        return _bad_values(bad, schema)

    if not pairs and not words:
        return _show_tool(tool_id, tool, args.as_json)

    if words:
        name = words[0]
        own = runner.commands(tool)
        if name not in own:
            err_out(t("console.tool_has_no_command", id=tool_id, name=name))
            if own:
                err_out(t("console.tool_commands", names=", ".join(sorted(own))))
            err_out(t("console.tool_run_hint", id=tool_id))
            return 2
        fn, helper = own[name]
        result = runner.call(tool, name, words[1:], pairs)
        if args.as_json:
            out(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        else:
            out(t("console.tool_result", id=tool_id, name=name,
              text=_one_line(runner.describe(result))))
        return 0 if result.get("ok") else 1

    written = runner.write_settings(tool, tool_id, pairs)
    if not written.get("ok"):
        err_out(str(written.get("error")))
        if written.get("known"):
            err_out(t("console.setting_ids", names=", ".join(written["known"])))
        return 2
    for key in sorted(pairs):
        out(t("console.setting_value", key=key,
                  value=written["values"].get(key)))
    return 0


def _bad_values(bad: dict, schema: dict) -> int:
    for key, item in sorted(bad.items()):
        default = schema[key][1] if key in schema else ""
        err_out(t("console.value_kind", key=key, kind=item["kind"],
                  value=item["value"]))
        err_out(t("console.setting_help", key=key, kind=item["kind"],
                  value=default))
    return 2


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
        table([[t("table.head.setting"), t("table.head.value"), t("table.head.type"), t("table.head.what_it_does")]] + rows)
    else:
        out(t("console.tool_no_settings"))
    out()
    if own:
        table([[t("table.head.command"), t("table.head.what_it_does")]] +
              [[name, spec[1] or "-"] for name, spec in sorted(own.items())])
    else:
        out(t("console.tool_no_commands", id=tool_id))
    out()
    store = runner.settings_path(tool_id)
    if os.path.exists(store):
        out(t("console.file_entry", path=store))
    else:
        out(t("console.no_settings_file", path=store))
    return 0
