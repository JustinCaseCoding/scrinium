"""The console sheets hide a closed dialog instead of letting its own display rule win.

``window.html`` and ``modern_ui/window.html`` carry their own ``.hidden`` rule
in the inline style block, and the console sheet is loaded after it. A rule
like ``.palette-scrim { display: flex; }`` in ``console.css`` therefore beats
the inline ``.hidden`` and the command palette stays on screen. The console
sheet declares the rule itself, with ``!important``, so the class always wins.
"""

from __future__ import annotations

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def test_the_console_sheet_hides_hidden_elements():
    for name in ("console.css", "modern_ui/console.css"):
        css = read("scrinium", *name.split("/"))
        assert ".hidden { display: none !important; }" in css, (
            f"{name} lets .palette-scrim or .console-confirm win over .hidden")
        assert ".palette-scrim" in css and "display: flex" in css


def test_both_pages_load_the_console_sheet_after_their_inline_rules():
    for name in ("window.html", "modern_ui/window.html"):
        html = read("scrinium", *name.split("/"))
        assert 'href="console.css"' in html, f"{name} does not load the console sheet"
        style_end = html.find("</style>")
        assert style_end > 0 and html.find('href="console.css"') > style_end, (
            f"{name} loads console.css before its inline rules")
