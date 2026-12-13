"""Argument parsers of the console commands: no built-in -h, `scrinium help` is the way."""

from __future__ import annotations

import argparse


def parser(prog: str, **kwargs) -> argparse.ArgumentParser:
    return argparse.ArgumentParser(prog=prog, add_help=False, **kwargs)
