
from __future__ import annotations

import argparse
import logging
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


def _encoding_of(stream) -> str:
    """The encoding a stream really writes, or empty when it cannot tell."""
    return (getattr(stream, "encoding", None) or "").lower()


def _can_encode(stream, text: str) -> bool:
    try:
        text.encode(_encoding_of(stream) or "ascii")
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def _ascii_safe(text: str, stream=None) -> str:
    """Fold icon glyphs, and fall back to ascii only for a narrow stream.

    A utf-8 stream carries umlauts and everything else as it is; only
    a stream that cannot encode the text gets the cp1252 replacement.
    """
    for src, dst in _FOLD.items():
        text = text.replace(src, dst)
    if stream is None or _can_encode(stream, text):
        return text
    narrowed = text.encode("cp1252", "replace").decode("cp1252")
    if _can_encode(stream, narrowed):
        return narrowed
    return text.encode("ascii", "replace").decode("ascii")


def _last_resort(stream, text: str) -> None:
    """Best effort when the stream refused the text; the log keeps it."""
    try:
        stream.write(text.encode("ascii", "replace").decode("ascii"))
        stream.flush()
    except Exception:
        LOG.exception("console fallback write failed")


def out(text: str = "") -> None:
    line = _ascii_safe(str(text), sys.stdout) + "\n"
    try:
        sys.stdout.write(line)
        sys.stdout.flush()
    except Exception:
        LOG.exception("console output failed")
        _last_resort(sys.stdout, line)


def err_out(text: str = "") -> None:
    try:
        sys.stderr.write(_ascii_safe(str(text), sys.stderr) + "\n")
        sys.stderr.flush()
    except Exception:
        LOG.exception("console error output failed")


LOG = logging.getLogger(__name__)

_force_utf8_stdio()

from . import commands
from . import i18n
from . import settings as settings_mod


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scrinium",
        description=i18n.t("cli.description"),
        epilog=i18n.t("cli.epilog", names=", ".join(commands.NAMES)),
        add_help=False,
    )
    p.add_argument("--json", action="store_true", dest="json",
                   help=i18n.t("cli.json"))
    p.add_argument("--version", "-V", action="store_true",
                   help=i18n.t("cli.version"))
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    i18n.set_lang(settings_mod.Settings.load().language)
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

    commands.show_help()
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
