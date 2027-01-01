"""`scrinium settings` and `scrinium config`."""

from __future__ import annotations

import json

from . import parsers
from .. import i18n
from .. import settings as settings_mod

from ..i18n import t
from .output import err_out, out, table
from .shared import (EDITABLE, GUIS, CONSOLE_STARTS, LANGUAGE_WORDS, OWN_COMMAND, THEMES,
                     _FIELD_ALIAS, _coerce, _summary)



def _print_settings(cfg) -> None:
    data = _summary(cfg)
    rows = [[key, "" if data[key] is None else data[key]] for key in EDITABLE]
    rows.append(["tools", len(data["tools"])])
    table([[t("table.head.setting"), t("table.head.value")]] + rows, gap=4)
    out()
    out(t("console.file_entry", path=settings_mod.config_path()))


def _transfer(cfg, action: str, words: list[str]) -> int:
    """`scrinium settings export [file]` and `import [file]` as .toolcfg."""
    from .. import toolcfg

    path = words[0] if words else toolcfg.default_path()
    if action == "export":
        result = toolcfg.export_to(path)
    else:
        result = toolcfg.import_from(path)
    if not result.get("ok"):
        err_out(result.get("message") or "failed")
        return 1
    if action == "export":
        out(t("console.toolcfg_exported", path=result.get("path", ""),
              count=result.get("settings", 0)))
    else:
        out(t("console.toolcfg_imported", path=result.get("path", ""),
              count=len(result.get("applied") or [])))
        i18n.set_lang(settings_mod.Settings.load().language)
    return 0


def settings_main(argv: list[str]) -> int:
    p = parsers.parser(
        prog="scrinium settings",
        description="Show or change settings without the window.",
        epilog="short forms: lang, theme, gui",
    )
    p.add_argument("words", nargs="*", metavar="FIELD=VALUE")
    p.add_argument("--json", action="store_true", dest="as_json")
    args = p.parse_args(argv)

    cfg = settings_mod.Settings.load()
    words = list(args.words)

    if words and words[0] in ("show", "list"):
        words = words[1:]

    if words and words[0] in ("export", "import"):
        return _transfer(cfg, words[0], words[1:])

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
                err_out(t("console.unknown_setting", key=word))
                err_out(t("console.setting_ids", names=", ".join(EDITABLE)))
                return 2
            if i + 1 >= len(words):
                err_out(t("console.setting_needs_value", key=word))
                return 2
            pairs.append(f"{key}={words[i + 1]}")
            i += 2
        for pair in pairs:
            key, sep, value = pair.partition("=")
            key = _FIELD_ALIAS.get(key.strip(), key.strip())
            if not sep or not key:
                err_out(t("console.expected_pair", pair=pair))
                return 2
            if key in OWN_COMMAND:
                err_out(t("console.own_command", key=key,
                          command=OWN_COMMAND[key]))
                return 2
            kind = EDITABLE.get(key)
            if kind is None:
                err_out(t("console.unknown_setting", key=key))
                err_out(t("console.setting_ids", names=", ".join(EDITABLE)))
                return 2
            if key == "theme" and value.strip().lower() not in THEMES:
                err_out(t("console.theme_choices", choices=" or ".join(THEMES),
                              value=value))
                return 2
            if key == "gui" and value.strip().lower() not in GUIS:
                err_out(t("console.gui_choices", choices=" or ".join(GUIS),
                              value=value))
                return 2
            if key == "console_on_start" and value.strip().lower() not in CONSOLE_STARTS:
                err_out(t("console.start_choices", choices=" or ".join(CONSOLE_STARTS),
                              value=value))
                return 2
            if key == "gui":
                value = value.strip().lower()
            if key == "console_on_start":
                value = value.strip().lower()
            if key == "language":
                code = LANGUAGE_WORDS.get(value.strip().lower())
                if code is None:
                    err_out(t("console.language_choices", value=value))
                    return 2
                value = code
            try:
                setattr(cfg, key, _coerce(kind, value))
            except ValueError:
                err_out(t("console.value_kind", key=key, kind=kind.__name__,
                            value=value))
                return 2
            changed = True
        if changed:
            cfg.save()
            cfg = settings_mod.Settings.load()
            i18n.set_lang(cfg.language)

    if args.as_json:
        out(json.dumps(_summary(cfg), indent=2, ensure_ascii=False))
        return 0
    _print_settings(cfg)
    return 0

