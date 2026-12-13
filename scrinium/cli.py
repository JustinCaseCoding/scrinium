
from __future__ import annotations

import argparse
import json
import os
import sys


def _force_utf8_stdio() -> None:
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is None:
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


_FOLD = {
    "✓": "OK", "✖": "X", "⚡": "*", "⚙": "", "✅": "OK",
    "📥": "", "🤖": "", "📁": "", "🎨": "", "📋": "", "📂": "",
    "⏭": "-", "↩": "<-", "ⓘ": "i", "🔍": "", "🔁": "",
    "→": "->", "–": "-", "—": "-", "…": "...", "·": "-",
    "•": "*", "»": '"', "«": '"',
}


def _ascii_safe(text: str) -> str:
    for src, dst in _FOLD.items():
        text = text.replace(src, dst)
    return text.encode("cp1252", "replace").decode("cp1252")


def out(text: str = "") -> None:
    line = _ascii_safe(str(text)) + "\n"
    try:
        sys.stdout.write(line)
        sys.stdout.flush()
    except (UnicodeEncodeError, ValueError, OSError):
        try:
            sys.stdout.write(line.encode("ascii", "replace").decode("ascii"))
            sys.stdout.flush()
        except Exception:
            pass


def err_out(text: str = "") -> None:
    try:
        sys.stderr.write(_ascii_safe(str(text)) + "\n")
        sys.stderr.flush()
    except Exception:
        pass


_force_utf8_stdio()

from . import commands
from . import i18n
from . import settings as settings_mod


def _wanted_lang(argv: list[str]) -> str:
    """Language before the parser runs, so --help shows the right words."""
    for i, word in enumerate(argv):
        if word == "--lang" and i + 1 < len(argv):
            return argv[i + 1]
        if word.startswith("--lang="):
            return word.split("=", 1)[1]
    return settings_mod.Settings.load().language


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scrinium",
        description=i18n.t("cli.description"),
        epilog=i18n.t("cli.epilog", names=", ".join(commands.NAMES)),
    )
    p.add_argument("--lang", choices=("de", "en"),
                   help=i18n.t("cli.lang"))
    p.add_argument("--json", action="store_true", dest="json",
                   help=i18n.t("cli.json"))
    p.add_argument("--check-update", action="store_true", dest="check_update",
                   help=i18n.t("cli.check_update"))
    p.add_argument("--version", "-V", action="store_true",
                   help=i18n.t("cli.version"))
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    lang = _wanted_lang(argv)
    i18n.set_lang(lang)
    if argv and argv[0] in commands.NAMES:
        return commands.dispatch(argv)
    if argv and not argv[0].startswith("-"):
        err_out(i18n.t("console.unknown_command", name=argv[0]))
        err_out(i18n.t("console.command_hint"))
        return 2
    parser = build_parser()
    args = parser.parse_args(argv)
    from . import VERSION

    if args.version:
        out(f"Scrinium {VERSION}")
        return 0

    lang = args.lang or lang
    i18n.set_lang(lang)

    if args.check_update:
        from . import updater

        info = updater.check_for_update(settings_mod.config_dir(), force=True)
        if args.json:
            out(json.dumps(info, indent=2, ensure_ascii=False))
        else:
            out(updater.describe(info, lang))
            if info.get("available") and info.get("url"):
                out(f"  {info['url']}")
        return 0 if not info.get("available") else 2

    parser.print_help()
    return 0


def _close_stdout() -> None:
    """A closed pipe (scrinium commands | head) must not end in a traceback."""
    try:
        sys.stdout.flush()
    except (BrokenPipeError, ValueError):
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        os.close(devnull)


def run_cli(argv: list[str] | None = None) -> int:
    try:
        return main(argv)
    except KeyboardInterrupt:
        return 130
    finally:
        _close_stdout()


if __name__ == "__main__":
    sys.exit(run_cli())
