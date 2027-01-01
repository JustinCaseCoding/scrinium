"""Entry helpers: bare call prints the help, ``window`` opens the window."""

from __future__ import annotations

import sys


def main(gui_when_bare: bool = False) -> int:
    """gui_when_bare is only for the double-click launcher (main.pyw)."""
    from scrinium.cli import run_cli

    if len(sys.argv) > 1 and sys.argv[1] == "--uninstall":
        from scrinium.installer import uninstall

        return uninstall()
    if len(sys.argv) > 1:
        return run_cli(sys.argv[1:])
    if gui_when_bare:
        return open_window()
    return run_cli([])


def open_window() -> int:
    _setup_logging()

    from scrinium.window import start

    return start()


_BASE_LOG = None


def _setup_logging() -> None:
    global _BASE_LOG
    import logging
    import os

    from scrinium.settings import config_dir

    try:
        cfg_path = config_dir()
        if _BASE_LOG is not None:
            # a second window keeps the handler the first one opened
            logging.basicConfig(handlers=_BASE_LOG.handlers, level=logging.INFO,
                                force=True)
            return
        logging.basicConfig(
            filename=os.path.join(cfg_path, "scrinium.log"),
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            encoding="utf-8",
            force=True,
        )
        _BASE_LOG = logging.getLogger()
    except Exception as exc:
        print(f"scrinium: no log file ({exc}).", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main(gui_when_bare=True))
