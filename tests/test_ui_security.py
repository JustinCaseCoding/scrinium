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
                or value.startswith("iconSvg(") or value.startswith("icon(") \
                or value.startswith("iconSvgWithClass("), (
                f"{name} writes a computed value into innerHTML: {value[:90]}")
    for name in ("picker.js", "tool_ui.js"):
        js = read("scrinium", name)
        assert "innerHTML" not in js.replace("innerHTML = ''", ""), (
            f"{name} still parses markup from data")


def test_no_page_carries_inline_scripts():
    """Every script comes from a file, so script-src 'self' is enough."""
    for name in PAGES:
        html = read("scrinium", name)
        blocks = re.findall(r"<script\b([^>]*)>", html)
        assert blocks, f"{name} loads no script at all"
        for attrs in blocks:
            assert re.search(r'\bsrc="[^"]+"', attrs), (
                f"{name} has an inline script: <script{attrs}>")
        assert "onclick=" not in html and "onload=" not in html, (
            f"{name} has an inline event handler a policy would block")


def test_every_page_has_a_strict_script_policy():
    """script-src allows 'unsafe-eval' on purpose: pywebview builds its
    window.pywebview.api with new Function and delivers call replies through
    evaluate_js (eval). Without it WebKitGTK blocks both, the API stays empty
    and every data-i18n label remains blank. Scripts still come from files
    only (no 'unsafe-inline'), and nothing is loaded from another origin."""
    for name in PAGES:
        html = read("scrinium", name)
        m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', html)
        assert m, f"{name} has no Content-Security-Policy meta tag"
        policy = dict(
            part.strip().split(" ", 1) for part in m.group(1).split(";") if part.strip())
        assert policy["default-src"] == "'self'", policy
        script = policy["script-src"].split()
        assert script[0] == "'self'", (
            f"{name} lets scripts come from anywhere but the files")
        assert set(script) <= {"'self'", "'unsafe-eval'"}, policy["script-src"]
        assert "unsafe-inline" not in policy["script-src"]
        assert "'unsafe-eval'" in script, (
            f"{name} blocks pywebview's new Function API with its script policy")
        assert policy["object-src"] == "'none'"
        assert policy["connect-src"] == "'none'"
        assert policy["base-uri"] == "'none'"
    # the policy must come before the first script or it is not enforced
    for name in PAGES:
        html = read("scrinium", name)
        assert html.index("Content-Security-Policy") < html.index("<script"), (
            f"{name} runs a script before the policy is in effect")
