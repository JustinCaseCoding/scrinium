"""The window pages must never turn data into markup.

A tool label arrives from a ``.tool`` package and can carry markup. When
the renderer concatenates it into an ``innerHTML`` string it runs in the
page, with access to ``pywebview.api`` - so every label has to reach the
DOM through ``textContent``.
"""

from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PAGES = ("window.html", "settings.html", "modern_ui/window.html")


def read(*parts: str) -> str:
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


def page_script(name: str) -> str:
    """The script file that belongs to a page - it runs with the page's rights."""
    return read("scrinium", os.path.splitext(name)[0] + ".js")


def test_action_labels_are_not_parsed_as_markup():
    """The undo button of the result card: label via textContent only."""
    for name in ("window.html", "modern_ui/window.html"):
        js = page_script(name)
        assert "'<span>' + (a[0]" not in js, (
            f"{name} still builds the action label into innerHTML")
        block = js[js.find("(STATE.result.actions || []).forEach"):]
        block = block[:block.find("resCard.appendChild(btn);")]
        assert block, f"{name} has no result action button"
        assert "btnLabel.textContent = a[0] || txt('undo');" in block, (
            f"{name} no longer sets the label through textContent")
        assert "btn.appendChild(btnLabel);" in block


def test_no_page_writes_data_into_innerhtml():
    """Only the fixed icon markup and clearing an element may use innerHTML."""
    for name in PAGES:
        html = read("scrinium", name)
        for m in re.finditer(r"\.innerHTML\s*=\s*([^;]+);", html + page_script(name)):
            value = m.group(1).strip()
            if value == "''":
                continue
            assert value == "iconSvg(name, 'text-[16px]')" \
                or value.startswith("iconSvg("), (
                f"{name} writes a computed value into innerHTML: {value[:90]}")
    for name in ("picker.js", "tool_ui.js"):
        js = read("scrinium", name)
        assert "innerHTML" not in js.replace("innerHTML = ''", ""), (
            f"{name} still parses markup from data")
