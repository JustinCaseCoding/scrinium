
from __future__ import annotations

import sys


def main() -> int:
    if len(sys.argv) > 1:
        from scrinium.cli import run_cli

        return run_cli(sys.argv[1:])

    _setup_logging()

    from scrinium.window import starten

    return starten()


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
    sys.exit(main())