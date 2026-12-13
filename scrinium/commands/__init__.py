"""Console subcommands of the cli."""

from __future__ import annotations

import os

from .. import i18n
from .. import settings as settings_mod
from .catalog_cmd import catalog_main
from .help_cmd import commands_main
from ..i18n import t
from .output import err_out, out
from .rules_cmd import rules_main
from .run_cmd import run_main
from .settings_cmd import config_main, settings_main
from .tool_cmd import tool_main
from .tools_cmd import tools_main


NAMES = ("run", "settings", "catalog", "tool", "rules", "tools",
         "config", "history", "undo", "stats", "folder", "path",
         "commands")


def dispatch(argv: list[str]) -> int:
    handler = {
        "run": run_main,
        "settings": settings_main,
        "config": config_main,
        "catalog": catalog_main,
        "tool": tool_main,
        "rules": rules_main,
        "tools": tools_main,
        "history": _flag("--history"),
        "stats": _flag("--stats"),
        "undo": _undo,
        "folder": _folder,
        "path": _path,
        "commands": commands_main,
    }[argv[0]]
    i18n.set_lang(settings_mod.Settings.load().language)
    return handler(argv[1:])


def _flag(name: str):
    def handler(argv: list[str]) -> int:
        from ..cli import main as cli_main

        return cli_main([name] + list(argv))

    return handler


def _undo(argv: list[str]) -> int:
    if len(argv) != 1:
        err_out(t("console.undo_needs_id"))
        return 2
    from ..cli import main as cli_main

    return cli_main(["--undo", argv[0]])


def _path(argv: list[str]) -> int:
    out(settings_mod.config_path())
    return 0


def _folder(argv: list[str]) -> int:
    cfg = settings_mod.Settings.load()
    where = str(cfg.downloads_folder or "").strip()
    if not where or not os.path.isdir(where):
        err_out(t("console.no_downloads_folder", path=where or "?"))
        return 2
    out(where)
    if argv and argv[0] in ("open", "--open"):
        import subprocess

        try:
            subprocess.Popen(["xdg-open", where], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError as exc:
            err_out(t("console.cannot_open_folder", error=exc))
            return 1
    return 0
