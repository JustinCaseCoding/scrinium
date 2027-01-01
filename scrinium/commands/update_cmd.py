"""`scrinium update check` asks GitHub, `scrinium update` pulls the newer one."""

from __future__ import annotations

import json

from .. import i18n, services, updater
from . import parsers
from .output import err_out, out


def _show(info: dict, as_json: bool) -> None:
    if as_json:
        out(json.dumps(info, indent=2, ensure_ascii=False))
        return
    out(updater.describe(info, i18n.get_lang()))
    if info.get("available"):
        for key in ("version", "size_h", "url"):
            if info.get(key):
                out(f"  {key:<10} {info[key]}")


def update_main(argv: list[str]) -> int:
    p = parsers.parser("scrinium update", description=i18n.t("update.description"))
    p.add_argument("words", nargs="*", metavar="check")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    words = [w for w in args.words if w]
    mode = "install"
    if words:
        if words[0] != "check":
            err_out(i18n.t("console.unknown_command", name=words[0]))
            err_out("update: check")
            return 2
        if len(words) > 1:
            err_out(i18n.t("console.unexpected_word", word=words[1]))
            return 2
        mode = "check"

    info = services.update_check()
    _show(info, args.as_json)

    if info.get("error"):
        return 1
    if mode == "check":
        return 2 if info.get("available") else 0
    if not info.get("available"):
        return 0

    result = services.update_install()
    if args.as_json:
        out(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result.get("ok") else 1
    if result.get("status") == "pulled":
        out(result.get("message", ""))
    elif result.get("ok"):
        out(i18n.t("update.installed", version=info.get("version", "")))
    else:
        err_out(i18n.t("update.install_failed",
                       msg=result.get("message", "")))
    return 0 if result.get("ok") else 1
