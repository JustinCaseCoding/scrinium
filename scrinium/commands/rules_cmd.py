"""`scrinium rules` and the file categories."""

from __future__ import annotations

import argparse

from .. import settings as settings_mod
from .. import categories as cat_mod

from ..i18n import t
from .output import err_out, out, table
from .shared import _valid_targets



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
            err_out(t("console.rules_add_usage"))
            return 2
        kind, value = args.words[0], args.words[1]
        target = args.words[2] if len(args.words) == 3 else ""
        if kind not in ("ext", "pattern"):
            err_out(t("console.bad_rule_kind", kind=kind))
            return 2
        if target and target not in _valid_targets():
            err_out(t("console.unknown_target", target=target))
            err_out("targets: " + ", ".join(_valid_targets()))
            return 2
        rule = cfg.rule_add(kind, value, target)
        if rule is None:
            err_out(t("console.bad_rule", kind=kind, value=value, target=target))
            return 2
        cfg.save()
        out(t("console.rule_added", kind=kind, value=value,
                       target=target or "default"))

    if args.action == "remove":
        if len(args.words) != 2:
            err_out(t("console.rules_remove_usage"))
            return 2
        if not cfg.rule_remove(args.words[0], args.words[1]):
            err_out(t("console.no_such_rule", rule=" ".join(args.words)))
            code = 2
        else:
            cfg.save()
            out(t("console.rule_removed", kind=args.words[0],
                    value=args.words[1]))

    if args.action in ("add", "remove") and not args.as_json:
        return code
    cfg = settings_mod.Settings.load()
    if args.as_json:
        out(json.dumps(list(cfg.rules), indent=2, ensure_ascii=False))
        return code
    if not cfg.rules:
        out(t("console.no_rules"))
        return code
    rows = [[r.get("kind", ""), r.get("value", ""), r.get("target", "")]
            for r in cfg.rules]
    table([[t("table.head.kind"), t("table.head.value"), t("table.head.goes_to")]] + rows)
    return code
