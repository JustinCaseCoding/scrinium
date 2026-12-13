
from __future__ import annotations

APP_NAME = "Scrinium"
APP_ID = "Scrinium"
VERSION = "2.0.0"

__all__ = [
    "APP_NAME",
    "APP_ID",
    "VERSION",
    "__version__",
]

__version__ = VERSION


def __getattr__(name):
    if name == "run_cli":
        from .cli import run_cli

        return run_cli
    if name == "load_config":
        from .config import load_config

        return load_config
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
