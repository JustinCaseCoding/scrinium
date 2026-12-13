"""Scrinium launcher - double-click entry point.

Kept tiny on purpose: everything lives in the ``scrinium`` package, so this
file stays readable and the PyInstaller spec has one obvious entry point.

Without words it opens the window, with words it runs the console cli::

    main.pyw help
    main.pyw settings lang de
"""

import os
import sys

# Support running from a frozen one-file build (sys._MEIPASS) as well as from
# a plain source checkout next to this file.
if not getattr(sys, "frozen", False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    # The window belongs to the double-click launcher, the console goes
    # through the same cli as ``scrinium``.
    from scrinium.launcher import main as start

    return start(gui_when_bare=True)


if __name__ == "__main__":
    sys.exit(main())