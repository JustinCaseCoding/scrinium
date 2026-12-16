
from __future__ import annotations

APP_NAME = "Scrinium"
APP_ID = "Scrinium"
REPO = "JustinCaseCoding/scrinium"
VERSION = "0.1.0-alpha.2"

__all__ = [
    "APP_NAME",
    "APP_ID",
    "REPO",
    "VERSION",
    "__version__",
]

__version__ = VERSION


def __getattr__(name):
    if name == "run_cli":
        from .cli import run_cli

        return run_cli
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
