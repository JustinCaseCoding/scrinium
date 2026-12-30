import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def test_tool_ui_global_and_style_rules():
    js = read("scrinium/tool_ui.js")
    assert set(re.findall(r"window\.(\w+)\s*=", js)) == {"ScriniumToolUI"}
    assert "document.createElement" in js
    assert "innerHTML" not in js.replace("innerHTML = ''", "")
    css = read("scrinium/tool_ui.css")
    assert ".tui-grid" in css
    assert "repeat(12, minmax(0, 1fr))" in css
    assert "@media" not in css or "prefers-color-scheme" in css


def test_tool_ui_uses_only_component_classes():
    js = read("scrinium/tool_ui.js")
    for name in ("tui-root", "tui-grid", "tui-section", "tui-btn",
                 "tui-field", "tui-chart"):
        assert name in js
    assert "iframe" not in js
    assert "eval(" not in js
    assert "new Function" not in js


def test_tool_ui_js_and_css_are_linked_in_order():
    html = read("scrinium/window.html")
    assert 'href="tool_ui.css"' in html
    assert 'src="tool_ui.js"' in html
    assert html.index("tool_ui.css") < html.index('src="tool_ui.js"')
    assert "ScriniumToolUI.render" in html
    assert "function loadToolUi()" in html


def test_tool_ui_path_picker_uses_a_language_key():
    js = read("scrinium/tool_ui.js")
    assert "ui.choose_folder" in js
    for code in ("en", "de"):
        keys = read("scrinium/language/" + code + ".py")
        assert '"ui.choose_folder"' in keys