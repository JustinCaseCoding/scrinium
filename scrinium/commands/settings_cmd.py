"""`scrinium settings` and `scrinium config`."""

from __future__ import annotations

import argparse
import json

from .. import settings as settings_mod

from .output import err_out, out, table
from .shared import (EDITABLE, LANGUAGE_WORDS, OWN_COMMAND, THEMES,
                     _FIELD_ALIAS, _coerce, _summary)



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
            if key == "language":
                code = LANGUAGE_WORDS.get(value.strip().lower())
                if code is None:
                    err_out(f"language is german or english, not {value}")
                    return 2
                value = code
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


def config_main(argv: list[str]) -> int:
    """Old name for settings, kept so scripts do not break."""
    words = list(argv)
    if words and words[0] == "path":
        out(settings_mod.config_path())
        return 0
    if words and words[0] in ("show", "set"):
        words = words[1:]
    return settings_main(words)
