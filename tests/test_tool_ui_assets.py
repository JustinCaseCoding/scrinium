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
    js = read("scrinium/window.js")
    assert "ScriniumToolUI.render" in js
    assert "function loadToolUi()" in js


def test_tool_ui_path_picker_uses_a_language_key():
    js = read("scrinium/tool_ui.js")
    assert "ui.choose_folder" in js
    for code in ("en", "de"):
        keys = read("scrinium/language/" + code + ".py")
        assert '"ui.choose_folder"' in keys


def test_both_windows_wire_reload_and_update():
    for name in ("scrinium/window.js", "scrinium/modern_ui/window.js"):
        js = read(name)
        assert "onReload: function (key) { return reloadToolUi(key); }" in js
        assert "function reloadToolUi(key)" in js
        assert "window.ScriniumToolUI.update(area, tree)" in js


def test_reload_language_key_exists_in_both_tables():
    for code in ("en", "de"):
        keys = read("scrinium/language/" + code + ".py")
        assert '"ui.reload"' in keys


def test_tool_ui_exports_update():
    js = read("scrinium/tool_ui.js")
    assert "update: update" in js
    assert "function update(container, tree)" in js


def test_the_two_tool_ui_scripts_stay_in_sync():
    assert read("scrinium/tool_ui.js") == read("scrinium/modern_ui/tool_ui.js")


def test_tool_ui_uses_material_three_tokens():
    css = read("scrinium/modern_ui/tool_ui.css")
    for token in ("--md-shape-", "--md-elevation-", "--md-state-", "--md-motion-",
                  "--md-surface-container-low", "--md-error-container", "--md-font"):
        assert token in css, token
    assert "var(--md-shape-full)" in css
    assert "outline: 3px solid var(--tui-primary)" in css
    assert "opacity: var(--md-state-disabled-content)" in css
    for old in ("border-radius: 28px", "border-radius: 12px", "border-radius: 20px", "border-radius: 16px 16px 4px 4px"):
        assert old not in css, f"tool_ui.css still mixes {old}"
    slices = re.findall(r"\.tui-chart-slice-\d \{ fill: ([^;]+); \}", css)
    assert slices and all(s.startswith("var(--md-") for s in slices), slices
    assert ".tui-table tbody tr:hover td" in css
    assert ".tui-table tbody tr:nth-child(even) td" in css
    assert "@media (max-width: 900px)" in css, "tables have no readable state at 900 px"
    assert ".tui-support" in css and ".tui-field-error" in css


def test_tool_ui_js_never_sends_html_and_keeps_value_capture():
    js = read("scrinium/tool_ui.js")
    assert "innerHTML" not in js.replace("innerHTML = ''", "")
    assert "data-tui-field" in js
    assert "collectValues" in js
    assert "tui-support" in js and "tui-field-error" in js
    assert "ui.choose_folder" in js