"""Console subcommands of the cli."""

from __future__ import annotations

from .. import i18n
from .. import settings as settings_mod
from .catalog_cmd import catalog_main
from .help_cmd import commands_main
from .output import out
from .run_cmd import run_main
from .settings_cmd import settings_main
from .tool_cmd import tool_main
from .tools_cmd import tools_main


NAMES = ("run", "settings", "catalog", "tool", "tools", "path", "commands")


def dispatch(argv: list[str]) -> int:
    handler = {
        "run": run_main,
        "settings": settings_main,
        "catalog": catalog_main,
        "tool": tool_main,
        "tools": tools_main,
        "path": _path,
        "commands": commands_main,
    }[argv[0]]
    i18n.set_lang(settings_mod.Settings.load().language)
    return handler(argv[1:])


def _path(argv: list[str]) -> int:
    out(settings_mod.config_path())
    return 0
