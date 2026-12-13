"""Package entry: window without flags, cli with flags.

Same path as ``main.pyw`` and the frozen build, so ``python -m scrinium``
behaves like the double-click launcher, not like a background job.
"""

from __future__ import annotations

import sys

from .launcher import main

if __name__ == "__main__":
    sys.exit(main())
