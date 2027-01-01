"""The console panel contract: markup, shared assets and key wiring."""

from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


PAGES = ("window.html", "modern_ui/window.html")


def test_both_windows_carry_the_console_panel():
    for name in PAGES:
        html = read("scrinium", *name.split("/"))
        for ident in ("consolePanel", "consoleTabs", "statusLogsContainer",
                      "consoleLevel", "consoleSearch", "consoleInput",
                      "consoleClearBtn", "consoleCopyBtn", "consoleJumpBtn",
                      "consoleToggleBtn", "consoleDryBtn", "consoleUnreadBadge",
                      "consoleConfirmBar", "commandPalette", "paletteInput",
                      "paletteList"):
            assert f'id="{ident}"' in html, f"{name} misses the console control {ident}"
        assert 'role="tablist"' in html
        assert 'data-console-panel="1"' in html


def test_the_console_assets_are_linked_in_order():
    for name in PAGES:
        html = read("scrinium", *name.split("/"))
        assert 'href="console.css"' in html, f"{name} never loads the console styles"
        assert 'src="console.js"' in html, f"{name} never loads the console script"
        assert html.index("console.css") < html.index('src="console.js"')
        assert html.index('src="console.js"') < html.index('src="window.js"')


def test_the_modern_console_assets_match_the_shared_ones():
    assert read("scrinium", "console.js") == read("scrinium", "modern_ui", "console.js")
    assert read("scrinium", "console.css") == read("scrinium", "modern_ui", "console.css")


def test_the_console_script_only_uses_text_content():
    js = read("scrinium", "console.js")
    assert "innerHTML" not in js.replace("innerHTML = ''", ""), (
        "console.js writes markup from data")
    assert "iframe" not in js
    assert "eval(" not in js
    assert "new Function" not in js


def test_the_console_markup_has_no_inline_handlers():
    for name in PAGES:
        html = read("scrinium", *name.split("/"))
        block = html[html.find("console-head"):html.find("</aside>")]
        assert "onclick=" not in block, f"{name} has an inline handler in the console"
        for m in re.finditer(r'<[^>]*data-i18n="[^"]+"[^>]*>(.*?)</', html, re.S):
            left = re.sub(r"<[^>]+>", "", m.group(1)).strip()
            assert not left, f"{name} keeps its own text next to a key: {left[:60]!r}"


def test_both_windows_mount_the_console():
    for name in ("window.js", "modern_ui/window.js"):
        js = read("scrinium", *name.split("/"))
        assert "function mountConsole()" in js
        assert "window.ScriniumConsole.mount(" in js
        assert "window.ScriniumConsole.append(" in js
        assert "window.ScriniumConsole.setActiveTool(" in js
        assert "function syncDry()" in js


def test_both_windows_bind_their_buttons_to_the_shared_commands():
    for name in ("window.js", "modern_ui/window.js"):
        js = read("scrinium", *name.split("/"))
        assert "window.ScriniumConsole.runCommand(t.id, 'run', []" in js, (
            f"{name} starts a tool without the command registry")
        assert "window.ScriniumConsole.runCommand(SELECTED, String(a[1]), [])" in js, (
            f"{name} runs a result action without the command registry")
        assert "window.ScriniumConsole.confirm(uiWid, key)" in js, (
            f"{name} never confirms a dangerous tool-ui event")
        assert "API.start_tool(t.id).then" in js, (
            f"{name} drops the legacy start path")


def test_the_spec_bundles_the_console_assets():
    spec = read("Scrinium.spec")
    assert '"console.js"' in spec and '"console.css"' in spec


def test_the_console_uses_only_language_keys_that_exist():
    from scrinium import texts

    keys = set(texts.all_keys())
    js = read("scrinium", "console.js")
    used = set(re.findall(r"t\('([a-z][a-z0-9_.]+)'", js))
    used = {key for key in used if not key.endswith("_")}
    missing = sorted(used - keys)
    assert not missing, f"console.js asks for unknown keys: {missing}"
    for name in PAGES:
        html = read("scrinium", *name.split("/"))
        used = set(re.findall(r'data-i18n(?:-aria-label|-placeholder)?="([^"]+)"', html))
        assert not (used - keys), f"{name} asks for unknown keys: {sorted(used - keys)}"
