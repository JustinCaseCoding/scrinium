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


def _setup_logging() -> None:
    import logging
    import os

    try:
        from scrinium.settings import config_dir

        cfg_path = config_dir()
        logging.basicConfig(
            filename=os.path.join(cfg_path, "scrinium.log"),
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            encoding="utf-8",
            force=True,
        )
    except Exception:
        pass


if __name__ == "__main__":
    sys.exit(main(gui_when_bare=True))
