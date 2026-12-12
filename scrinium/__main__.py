"""Package entry: window without flags, cli with flags.

Same path as ``main.pyw`` and the frozen build, so ``python -m scrinium``
behaves like the double-click launcher instead of sorting behind the user's
back.
"""

from __future__ import annotations

import sys

from .launcher import main

if __name__ == "__main__":
    sys.exit(main())
