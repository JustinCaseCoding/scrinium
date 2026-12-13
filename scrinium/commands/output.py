"""Printing helpers for the console."""

from __future__ import annotations


def out(text: str = "") -> None:
    from ..cli import out as _out

    _out(text)


def err_out(text: str = "") -> None:
    from ..cli import err_out as _err

    _err(text)


def table(rows: list[list[str]], gap: int = 2) -> None:
    """Print rows with every column left aligned to the same width."""
    if not rows:
        return
    widths = [0] * max(len(r) for r in rows)
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    for row in rows:
        cells = [str(c).ljust(widths[i]) for i, c in enumerate(row)]
        out(("  " + (" " * gap).join(cells)).rstrip())


def _plural(count: int) -> str:
    from ..i18n import t

    return t("console.tool_one" if count == 1 else "console.tool_many", count=count)
