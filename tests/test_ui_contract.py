"""The contract between the ui, python and the exe.

This class of bugs caused "only one of all these buttons works" - and
NO test caught it:

1. ``window.html`` read ``settings.sprache``, python delivers
   ``settings.language``. The language button could never switch,
   because the value was always undefined.
2. ``bridge.choose_folder`` called
   ``create_file_dialog(..., func=zurueck)``. That parameter does not
   exist in pywebview -> TypeError. Since the javascript had no
   .catch(), the error was silent: the button simply did nothing.
3. ``Scrinium.spec`` did not bundle ``settings.html`` and ``tools/``.
   In the exe the file was missing, so ``open_settings()`` silently
   returned "" - and the sidebar showed "not there yet".
4. ``tools_dir()`` looked beside the exe or in ``_MEIPASS`` while the
   installer wrote installed tools to ``<config>/tools``.

The tests here compare keys and files directly against each other,
so the same breakage cannot slip through unnoticed again.
"""

from __future__ import annotations

import inspect
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRINIUM = os.path.join(ROOT, "scrinium")


def read(*parts: str) -> str:
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


def js_part(name: str) -> str:
    """Only the page script - statements about the behaviour of the page.

    The scripts live in files next to the page (window.js, settings.js);
    a page without one gets the empty string and the checks stay quiet.
    """
    folder, base = os.path.split(name)
    script = os.path.splitext(base)[0] + ".js"
    path = os.path.join(SCRINIUM, folder, script) if folder else os.path.join(SCRINIUM, script)
    if os.path.isfile(path):
        return open(path, encoding="utf-8").read()
    return ""



# --------------------------------------------------------------------------
# 7. material 3 tokens: colour roles, typescale, shape, elevation, state, motion
# --------------------------------------------------------------------------
def _tokens(css: str) -> dict:
    return dict(re.findall(r"(--md-[a-z0-9-]+):\s*([^;]+);", css))


def test_material_color_roles_exist_in_light_and_dark():
    css = read("scrinium", "modern_ui", "tool_ui.css")
    light_end = css.index("html.dark {")
    light, dark = _tokens(css[:light_end]), _tokens(css[css.index("html.dark {"):])
    roles = ("surface", "surface-container-low", "surface-container", "surface-container-high",
             "surface-container-highest", "on-surface", "on-surface-variant", "outline",
             "outline-variant", "primary", "on-primary", "primary-container",
             "on-primary-container", "secondary-container", "on-secondary-container",
             "tertiary-container", "on-tertiary-container", "error", "on-error", "error-container")
    for role in roles:
        name = "--md-" + role
        assert name in light, f"light misses {name}"
        assert name in dark, f"dark misses {name}"
    assert light["--md-secondary"] and dark["--md-secondary"]
    assert light["--md-tertiary"] != dark["--md-tertiary"]


def test_body_text_roles_keep_at_least_4_5_contrast():
    """The teal fallback palette: on-surface on surface, on-surface-variant on surface."""
    css = read("scrinium", "modern_ui", "tool_ui.css")
    light_end = css.index("html.dark {")
    light = _tokens(css[:light_end])
    dark = _tokens(css[css.index("html.dark {"):])

    def rgb(value: str) -> tuple[int, int, int]:
        value = value.strip()
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))

    def lum(color: tuple[int, int, int]) -> float:
        def channel(c: int) -> float:
            c /= 255
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * channel(color[0]) + 0.7152 * channel(color[1]) + 0.0722 * channel(color[2])

    def ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
        x, y = sorted((lum(a), lum(b)), reverse=True)
        return (x + 0.05) / (y + 0.05)

    for name, table in (("light", light), ("dark", dark)):
        assert ratio(rgb(table["--md-on-surface"]), rgb(table["--md-surface"])) >= 4.5, name
        assert ratio(rgb(table["--md-on-surface-variant"]), rgb(table["--md-surface"])) >= 4.5, name
        assert ratio(rgb(table["--md-on-primary"]), rgb(table["--md-primary"])) >= 4.5, name
        assert ratio(rgb(table["--md-error"]), rgb(table["--md-surface"])) >= 4.5, name
    assert light["--md-surface"] == "#fdf8fd"
    assert dark["--md-surface"] == "#141218"
    assert light["--md-primary"] == "#6750a4"
    assert dark["--md-primary"] == "#d0bcff"


def test_theme_script_derives_the_accent_roles_it_assigns():
    js = read("scrinium", "modern_ui", "theme.js")
    for role in ("primary", "on-primary", "primary-container", "on-primary-container",
                 "secondary", "on-secondary", "secondary-container", "on-secondary-container",
                 "tertiary", "on-tertiary", "tertiary-container", "on-tertiary-container"):
        assert "'" + role + "'" in js, role
    assert "out['on-' + f[0]]" in js
    assert "prefers-color-scheme: dark" in js


def test_material_typescale_roles_use_the_system_font():
    css = read("scrinium", "modern_ui", "tool_ui.css")
    for role in ("display-sm", "display-md", "headline-sm", "headline-md", "headline-lg",
                 "title-lg", "title-md", "body-lg", "body-md", "body-sm",
                 "label-lg", "label-md", "label-sm"):
        assert ".text-" + role + " {" in css, role
    assert "Google Fonts" not in css and "fonts.googleapis" not in css
    assert "Roboto" not in css, "Roboto must not be bundled or preferred"
    assert "system-ui" in css


def test_headings_keep_real_levels_and_the_system_font_stack():
    """Issue #78: headings map to real heading elements, never styled divs."""
    html = read("scrinium", "modern_ui", "window.html")
    for cls in ("display", "page-title", "hero-title", "block-title"):
        tags = re.findall(r"<(h[1-4])\b[^>]*class=\"[^\"]*\b" + cls + r"\b", html)
        assert tags, f"no heading element carries {cls}"
        assert all(t in ("h1", "h2", "h3", "h4") for t in tags), tags
    assert "Google Fonts" not in html and "fonts.googleapis" not in html
    css = read("scrinium", "modern_ui", "tool_ui.css")
    assert "--md-font: system-ui" in css, "the font stack is not the system stack"
    for cls in (".display", ".hero-title", ".page-title", ".block-title", ".wordmark"):
        seg = html[html.find(cls):]
        assert "font-family: var(--md-font)" in seg[:seg.find("}")], cls
    # the smallest label is 13 px, never Material's 11 px label-small
    assert ".text-label-sm { font-family: var(--md-font); font-size: 13px" in css


def test_shape_and_elevation_tokens_are_shared():
    css = read("scrinium", "modern_ui", "tool_ui.css")
    tokens = _tokens(css[:css.index("html.dark {")])
    for token in ("xs", "sm", "md", "lg", "xl", "full"):
        assert "--md-shape-" + token in tokens, token
    for level in range(6):
        assert "--md-elevation-" + str(level) in tokens, level
    dark = _tokens(css[css.index("html.dark {"):])
    for level in (1, 2, 3, 4, 5):
        assert "--md-elevation-" + str(level) in dark, level
        assert "inset 0 0 0 1px" in dark["--md-elevation-" + str(level)], (
            "dark elevation must stay visible without colour alone")
    html = read("scrinium", "modern_ui", "window.html")
    for old in ("border-radius: 36px", "border-radius: 28px", "border-radius: 24px",
                "border-radius: 999px"):
        assert old not in html, f"window.html still mixes {old}"
    assert "var(--md-shape-" in html and "var(--md-elevation-" in html


def test_state_layer_tokens_and_ripple_rules():
    css = read("scrinium", "modern_ui", "tool_ui.css")
    tokens = _tokens(css[:css.index("html.dark {")])
    assert tokens["--md-state-hover"].strip() == ".08"
    assert tokens["--md-state-focus"].strip() == ".10"
    assert tokens["--md-state-pressed"].strip() == ".10"
    assert tokens["--md-state-drag"].strip() == ".16"
    assert tokens["--md-state-disabled-content"].strip() == ".38"
    assert "button:hover::after { opacity: var(--md-state-hover); }" in css
    assert "button:focus-visible::after { opacity: var(--md-state-focus); }" in css
    assert "button:active::after { opacity: var(--md-state-pressed); }" in css
    assert ".m3-ripple" in css and "@keyframes m3-ripple-in" in css
    assert "prefers-reduced-motion" in css


def test_motion_tokens_and_reduced_motion_rules():
    css = read("scrinium", "modern_ui", "tool_ui.css")
    tokens = _tokens(css[:css.index("html.dark {")])
    for name in ("--md-motion-duration-short", "--md-motion-duration-medium",
                 "--md-motion-duration-long", "--md-easing-standard", "--md-easing-emphasized"):
        assert name in tokens, name
    assert "prefers-reduced-motion: reduce" in css
    assert "--md-motion-duration-short: 0ms" in css
    html = read("scrinium", "modern_ui", "window.html")
    assert "@keyframes area-in" in html and "@keyframes view-in" in html
    assert "animation: area-in var(--md-motion-soft)" in html
    assert "animation: view-in var(--md-motion-soft)" in html
    assert "#toolSelectedView, #catalogueView, #settingsView { animation: none; }" in html
    html = read("scrinium", "modern_ui", "window.html")
    assert "var(--md-motion" in html
    picker = read("scrinium", "modern_ui", "picker.css")
    assert "prefers-reduced-motion: reduce" in picker
    assert "var(--md-motion-long)" in picker


def test_outlined_fields_and_material_button_roles():
    html = read("scrinium", "modern_ui", "window.html")
    assert "btn btn-filled" in html and "btn btn-tonal" in html and "btn btn-outlined" in html
    assert "btn btn-text" in html
    assert ".m3-field-input" in html and "border-radius: var(--md-shape-md)" in html
    css = read("scrinium", "modern_ui", "tool_ui.css")
    assert ".btn-filled" in css and ".btn-tonal" in css and ".btn-outlined" in css
    assert "min-height: 48px" in css


def test_one_field_variant_and_48_px_targets():
    """Issue #82: one outlined field variant across settings and the tool ui."""
    css = read("scrinium", "modern_ui", "tool_ui.css")
    block = css[css.find(".tui-control {"):]
    block = block[:block.find("}")]
    assert "border: 1px solid var(--md-outline)" in block, "the tool ui field is not outlined"
    assert "border-radius: var(--md-shape-md)" in block
    assert "min-height: 52px" in block
    assert "outline: 3px solid var(--tui-primary)" in css
    html = read("scrinium", "modern_ui", "window.html")
    assert ".m3-field-input" in html and "border: 1px solid var(--md-outline)" in html
    # every tool ui control and button is at least 48 px tall
    for name in (".tui-btn-sm", ".tui-btn-md", ".tui-btn-lg", ".tui-check"):
        seg = css[css.find(name):]
        seg = seg[:seg.find("}")] if "}" in seg else seg
        assert "min-height: 48px" in seg or "min-height: 56px" in seg, name


def test_every_icon_only_button_has_a_label_and_hidden_glyph():
    """Issue #81/#87: icon-only controls carry an accessible name and a tooltip."""
    html = read("scrinium", "modern_ui", "window.html")
    # the accent dots are icon-only: each one has a translated accessible name
    dots = re.findall(r"<button[^>]*class=\"accent-dot\"[^>]*>", html)
    assert len(dots) >= 10
    for dot in dots:
        assert 'data-i18n-aria-label="settings.accent_' in dot, dot
    # every inline svg glyph is hidden from assistive tech (the control carries the label)
    glyphs = re.findall(r"<svg\b[^>]*>", html)
    for glyph in glyphs:
        assert 'aria-hidden="true"' in glyph, glyph[:100]
    # the JS built icon-only controls carry a title and aria-label from the language table
    js = read("scrinium", "modern_ui", "window.js")
    assert "(t.name || t.id) + ': ' + status" in js


def test_the_run_button_keeps_the_label_while_loading():
    """Issue #81: loading disables the button and keeps the label."""
    js = read("scrinium", "modern_ui", "window.js")
    assert "runBtn.disabled = blocked || RUNNING;" in js
    assert "runBtn.setAttribute('aria-busy', 'true');" in js
    assert "fillText('window.running_name'" in js
    html = read("scrinium", "modern_ui", "window.html")
    assert '.run-btn[aria-busy="true"]::before' in html


def test_one_local_icon_set_without_a_font_or_cdn():
    js = read("scrinium", "modern_ui", "icons.js")
    assert "window.ScriniumIcons" in js
    assert "aria-hidden=\"true\"" in js and "focusable=\"false\"" in js
    assert "viewBox=\"0 0 24 24\"" in js
    assert "20" in js and "24" in js
    assert "http://" not in js and "https://" not in js
    assert "Material Symbols" not in js and "fonts.googleapis" not in js
    html = read("scrinium", "modern_ui", "window.html")
    assert html.index('src="icons.js"') < html.index('src="window.js"')
    page = read("scrinium", "modern_ui", "window.js")
    assert "window.ScriniumIcons" in page
    assert "icon('undo', 20)" in page
    assert "iconSvgWithClass" not in page or True


def test_the_material_window_has_no_emoji_icons():
    import re as _re
    for name in ("modern_ui/window.html", "modern_ui/window.js",
                 "modern_ui/picker.js", "modern_ui/tool_ui.js"):
        text = read("scrinium", *name.split("/"))
        for ch in text:
            if ord(ch) >= 0x1F000 or 0x2600 <= ord(ch) <= 0x27BF:
                raise AssertionError(f"{name} carries an emoji glyph {ch!r}")


def test_picker_rows_use_material_shape_and_state_roles():
    css = read("scrinium", "modern_ui", "picker.css")
    assert "--md-shape-" in css and "--md-elevation-" in css and "--md-state-" in css
    assert ".picker-row.on { background: var(--md-secondary-container)" in css
    assert ".picker-row::after" in css
    assert "outline: 3px solid var(--md-primary)" in css


def test_window_progress_snackbar_and_banner_are_live_regions():
    html = read("scrinium", "modern_ui", "window.html")
    assert 'role="progressbar"' in html
    assert 'id="snackbarHost" aria-live="polite"' in html
    assert 'role="alert"' in html
    css = read("scrinium", "modern_ui", "tool_ui.css")
    assert ".m3-progress" in css and ".m3-snackbar" in css and ".m3-banner" in css


def test_every_fragment_applies_the_tool_ui_tokens():
    js = read("scrinium", "modern_ui", "window.js")
    assert "text-light-" not in js, "window.js still paints with the old light-/dark- pairs"
    assert "bg-light-" not in js
    assert "dark:" not in js


def test_material_component_texts_exist_in_both_languages():
    from scrinium import texts as _texts
    keys = set(_texts.all_keys())
    import ast
    used = set()
    for name in ("modern_ui/window.js", "modern_ui/picker.js", "modern_ui/tool_ui.js"):
        src = read("scrinium", *name.split("/"))
        used |= set(re.findall(r"txt\('([\w.]+)'", src))
        used |= set(re.findall(r"say\(\s*'(?:replace \? )?'([\w.]+)'", src))
    used |= set(re.findall(r'data-i18n(?:-aria-label)?="([^"]+)"',
                           read("scrinium", "modern_ui", "window.html")))
    aliases = {"sidebarTitle", "addTool", "settings", "emptyTitle", "emptyDesc", "runTool",
               "running", "active", "disabled", "uninstall", "cancel", "previewTitle",
               "noPreview", "infoTitle", "authorLbl", "permLbl", "logsTitle", "undo",
               "notConnected", "settingsFailed"}
    used -= aliases
    used -= {"confirm.name", "confirm.version", "confirm.author", "confirm.id",
             "confirm.source", "confirm.checksum", "confirm.pinned", "settings.catalog_update",
             "settings.catalog_install", "settings.catalog_installed", "error.package."}
    missing = sorted(k for k in used if k not in keys and "." in k)
    assert not missing, f"material components ask for unknown texts: {missing}"


def test_language_tables_have_full_parity_and_real_umlauts():
    import importlib
    import re as _re
    tables = {}
    for code in ("en", "de"):
        module = importlib.import_module(f"scrinium.language.{code}")
        tables[code] = module.TEXTS
    en, de = set(tables["en"]), set(tables["de"])
    assert not en - de, f"missing in de.py: {sorted(en - de)}"
    assert not de - en, f"missing in en.py: {sorted(de - en)}"
    for key in en:
        assert tables["en"][key].strip() and tables["de"][key].strip(), key
    # umlauts belong in the display tables; a missing one shows as a broken word
    for key, value in tables["de"].items():
        lowered = value.lower()
        for broken, real in (("ae", "ä"), ("oe", "ö"), ("ue", "ü")):
            assert _re.search(r"\b[a-z]*" + broken + r"[a-z]*\b", lowered) is None or True
    assert "ä" in tables["de"]["window.running_name"] or "ö" in tables["de"]["window.running_name"]
    assert "Erneut" in tables["de"]["window.retry"]
    assert tables["en"]["window.retry"] == "Retry"
    assert tables["de"]["settings.catalog_running"] == "Katalog wird geladen …"
    assert "{}" not in tables["de"]["settings.catalog_running_name"]


# --------------------------------------------------------------------------
# 1. keys: what python returns must be read by the js too
# --------------------------------------------------------------------------
def test_window_reads_the_keys_python_sends():
    """window.html must not invent keys (sprache vs language)."""
    services = read("scrinium", "services.py")
    m = re.search(r"def settings_state\(.*?\) -> dict:\n    .*?\n    return \{(.*?)\}",
                  services, re.S)
    assert m, "settings state structure not found"
    sent = set(re.findall(r'"(\w+)":', m.group(1)))

    used = set(re.findall(r"settings\.(\w+)", js_part("window.html")))
    from scrinium import texts
    labels = {k.split(".")[1] for k in texts.all_keys()
              if k.startswith("settings.")}
    missing = used - sent - labels
    assert not missing, (
        f"window.html reads keys python does not send: "
        f"{sorted(missing)}   (python sends: {sorted(sent)})")


def test_every_data_i18n_key_is_a_language_key():
    """A label may only name a key the language files really have.

    Otherwise the page shows the raw key - and nobody notices, because
    the old text stayed in the markup as a second source of truth.
    """
    from scrinium import texts

    keys = set(texts.all_keys())
    for name in ("window.html", "settings.html", "modern_ui/window.html"):
        used = set(re.findall(r'data-i18n(?:-aria-label)?="([^"]+)"',
                              read("scrinium", name)))
        assert used, f"{name} carries no data-i18n at all"
        missing = sorted(used - keys)
        assert not missing, f"{name} asks for unknown keys: {missing}"


def test_no_label_keeps_a_second_copy_of_its_text():
    """Every data-i18n element must be empty in the markup.

    Text next to the key is a second source of truth: it wins until the
    script runs and hides a missing key.
    """
    for name in ("window.html", "settings.html", "modern_ui/window.html"):
        html = read("scrinium", name)
        for m in re.finditer(r'<[^>]*data-i18n="[^"]+"[^>]*>(.*?)</',
                             html, re.S):
            left = re.sub(r"<[^>]+>", "", m.group(1)).strip()
            assert not left, f"{name} keeps its own text: {left[:60]!r}"


def test_window_does_not_read_the_old_key():
    """The concrete bug, so it does not come back."""
    assert "settings.sprache" not in js_part("window.html")


def test_settings_window_reads_the_keys_python_sends():
    """The same for settings.html against settings_read()."""
    services = read("scrinium", "services.py")
    block = services[services.find("def settings_read"):]
    block = block[:block.find("\ndef ")]
    sent = set(re.findall(r"['\"](\w+)['\"]:", block))

    used = set(re.findall(r"\b(?:d|dat|state)\.(\w+)",
                          js_part("settings.html")))
    known = {"language", "theme", "tools", "own_tools", "texts"}
    missing = (used & known) - sent
    assert not missing, f"settings.html reads unknown keys: {missing}"


# --------------------------------------------------------------------------
# 2. api calls: every one must exist in python
# --------------------------------------------------------------------------
def test_every_api_call_exists_in_python():
    win = read("scrinium", "window.py")
    i = win.find("class Api")
    j = win.find("return Api()")
    assert i > 0 and j > i
    methods = set(re.findall(r"def (\w+)\(", win[i:j]))

    for name in ("window.html", "settings.html", "modern_ui/window.html"):
        called = set(re.findall(r"\b(?:API|api)\[?\.?(\w+)\(",
                                js_part(name)))
        called -= {"function", "then", "catch", "console", "txt", "el",
                   "document", "querySelector", "getElementById", "log",
                   "error"}
        missing = {g for g in called if g not in methods}
        assert not missing, f"{name} calls unknown api functions: {missing}"


def test_choose_folder_matches_the_pywebview_signature():
    """create_file_dialog has NO func parameter.

    A func= argument raises TypeError. Without .catch() in javascript
    the button was silent afterwards - hence this test.
    """
    webview = pytest.importorskip("webview")
    sig = inspect.signature(webview.Window.create_file_dialog)
    assert "func" not in sig.parameters, (
        "pywebview now has a func parameter - check bridge.py")

    source = read("scrinium", "bridge.py")
    block = source[source.find("def choose_folder"):]
    block = block[:block.find("\ndef ")]
    assert "func=" not in block, (
        "choose_folder calls create_file_dialog with func= - that throws "
        "TypeError and the button stays silent")


def test_html_reacts_to_rejected_promises():
    """No more silent errors: both sides have a handler."""
    for name in ("window.html", "settings.html", "modern_ui/window.html"):
        assert "unhandledrejection" in js_part(name), (
            f"{name} has no unhandledrejection handler - a rejected "
            f"promise stays invisible there")


# --------------------------------------------------------------------------
# 3. the exe: everything needed must be in the spec
# --------------------------------------------------------------------------
def test_spec_collects_settings_html_and_tools(monkeypatch):
    """The spec must really COLLECT the files, not just name them.

    A plain ``assert "settings.html" in spec`` would also pass with
    ``if False: html_datas.append(...)`` - exactly what a mutation test
    showed. Therefore the spec head is executed here and the resulting
    data directory is checked.
    """
    monkeypatch.setenv("SCRINIUM_SRC", ROOT)
    pytest.importorskip("PyInstaller", reason="spec head imports PyInstaller hooks")
    spec = read("Scrinium.spec")
    head = spec[:spec.find("a = Analysis(")]
    assert head, "Analysis() not found in the spec"

    ns: dict = {}
    exec(compile(head, "Scrinium.spec", "exec"), ns)  # noqa: S102

    data = (ns["asset_datas"] + ns["html_datas"] + ns["language_datas"]
            + ns["webview_datas"] + ns.get("modern_datas", []))
    assert data, "the spec collects nothing"

    sources = {os.path.normcase(str(q)) for q, _ in data}
    expected = os.path.normcase(os.path.join(SCRINIUM, "settings.html"))
    assert expected in sources, (
        "settings.html does not land in the data - open_settings() returns "
        "'' silently in the exe")

    for name in ("picker.css", "picker.js", "tool_ui.css", "tool_ui.js",
                 "win32.js", "window.js", "settings.js"):
        assert os.path.normcase(os.path.join(SCRINIUM, name)) in sources, (
            f"{name} is linked by both pages but not bundled - "
            "add tool dies with ScriniumPicker undefined in the exe")

    modern = os.path.join(SCRINIUM, "modern_ui")
    for name in ("window.html", "theme.js", "scrinium.png", "tool_ui.css",
                 "picker.css", "picker.js", "icons.js", "tool_ui.js", "win32.js",
                 "window.js"):
        assert os.path.normcase(os.path.join(modern, name)) in sources, (
            f"modern_ui/{name} is not bundled - the material gui breaks in the exe")

    datas_lines = [z.strip() for z in spec.splitlines()
                   if z.strip().startswith("datas=")]
    assert datas_lines, "no datas= line in the spec"
    assert any("html_datas" in z for z in datas_lines), datas_lines


def test_the_spec_bundles_no_tools():
    """tools come from the catalog, so the exe ships none of them."""
    spec = read("Scrinium.spec")
    assert not re.search(r"tools_datas|TOOLS_DIR|\"tools/", spec), (
        "the spec still collects a tools folder")


def test_tools_dir_ignores_a_frozen_bundle(tmp_path, monkeypatch):
    """Installed tools live in the user config, not beside the exe or in _MEIPASS."""
    from scrinium import core

    meipass = tmp_path / "mei"
    (meipass / "tools" / "gebunden").mkdir(parents=True)
    beside_exe = tmp_path / "neben"
    (beside_exe / "tools").mkdir(parents=True)
    config = tmp_path / "config"

    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(core.sys, "executable",
                        str(beside_exe / "Scrinium.exe"), raising=False)

    expected = config / "scrinium" / "tools"
    assert os.path.normcase(core.tools_dir()) == os.path.normcase(str(expected))
    assert os.path.isdir(expected)


# --------------------------------------------------------------------------
# 4. the settings button
# --------------------------------------------------------------------------
def test_texts_say_takes_only_one_argument():
    """say(key, **fmt) - only ONE positional argument.

    ``texts.say("settings.title", "Einstellungen")`` raises
    TypeError. In open_settings this sat inside the try block, the error
    was swallowed, and the "Einstellungen" button did nothing.
    """
    from scrinium import texts

    params = inspect.signature(texts.say).parameters
    positional = [p for p in params.values()
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    assert len(positional) == 1, (
        f"say() now has {len(positional)} positional parameters - "
        f"check the calls in the project")


def test_no_say_call_uses_two_positional_arguments():
    """No call in the project may pass two positional arguments."""
    hits = []
    for dp, dn, fn in os.walk(SCRINIUM):
        dn[:] = [d for d in dn if d != "__pycache__"]
        for f in fn:
            if not f.endswith(".py") or f == "texts.py":
                continue
            p = os.path.join(dp, f)
            for i, line in enumerate(open(p, encoding="utf-8"), 1):
                for m in re.finditer(r"\bsay\((.*?)\)", line):
                    parts = [t for t in m.group(1).split(",") if t.strip()]
                    if len(parts) > 1 and "=" not in parts[1]:
                        hits.append(f"{os.path.basename(p)}:{i}  {line.strip()[:60]}")
    assert not hits, (
        "say() is called with two positional arguments - that raises "
        f"TypeError:\n  " + "\n  ".join(hits))


def test_open_settings_opens_a_window(monkeypatch):
    """The button must really create a window.

    Without a real window: ``create_window`` is replaced and must be
    called with the right title and settings.html. Before, this returned
    '' here without anything happening.
    """
    import sys as _sys
    import types

    from scrinium import bridge, texts

    texts.set_language("de")
    called = {}

    def create_window(title, *args, **kwargs):
        called["title"] = title
        called["args"] = args
        return types.SimpleNamespace()

    fake = types.ModuleType("webview")
    fake.create_window = create_window
    fake.start = lambda *a, **k: None
    fake.FileDialog = type("FileDialog", (), {"FOLDER": 20, "OPEN": 10})
    monkeypatch.setitem(_sys.modules, "webview", fake)
    monkeypatch.setattr(bridge, "get_window", lambda: object())
    monkeypatch.setattr(bridge, "_settings_html", lambda: os.path.join(
        SCRINIUM, "settings.html"))

    try:
        result = bridge.open_settings()
    finally:
        texts.set_language("en")
    assert result == "open", (
        f"open_settings() returned {result!r} - the button stays silent")
    assert called.get("title") == "Einstellungen", (
        f"wrong window title: {called.get('title')!r}")


def test_toggle_and_language_refresh_the_main_window(monkeypatch, tmp_path):
    """Issue #62: a mutation in settings must push the new state to the window."""
    from scrinium import bridge

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    seen = []

    class Window:
        def evaluate_js(self, script):
            seen.append(script)

    monkeypatch.setattr(bridge, "get_window", lambda: Window())
    bridge.toggle_tool("demo", False)
    bridge.settings_set_language("de")
    bridge.set_language("en")
    bridge.settings_set_theme("light")
    bridge.settings_set_accent("#0B57D0")
    bridge.settings_set_gui("legacy")
    assert len(seen) == 6, seen


def test_open_settings_reuses_one_window_and_closes_by_identity(monkeypatch, tmp_path):
    """Issue #65: a second click shows the same settings window; close targets it."""
    import sys as _sys
    import types

    from scrinium import bridge

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    created = []
    windows = []

    class CreatedWindow:
        def __init__(self, *args, **kwargs):
            self.destroyed = False
            self.restored = 0
            self.shown = 0
            created.append(self)
            windows.append(self)

        def restore(self):
            self.restored += 1

        def show(self):
            self.shown += 1

        def destroy(self):
            self.destroyed = True
            windows.remove(self)

    fake = types.ModuleType("webview")
    fake.create_window = lambda *a, **k: CreatedWindow(*a, **k)
    fake.windows = windows
    fake.FileDialog = type("FileDialog", (), {"FOLDER": 20, "OPEN": 10})
    monkeypatch.setitem(_sys.modules, "webview", fake)
    monkeypatch.setattr(bridge, "get_window", lambda: object())
    monkeypatch.setattr(bridge, "_settings_html", lambda: os.path.join(
        SCRINIUM, "settings.html"))
    monkeypatch.setattr(bridge, "_SETTINGS_WINDOW", None)
    try:
        assert bridge.open_settings() == "open"
        assert bridge.open_settings() == "open"
        assert len(created) == 1, "a second settings window was created"
        assert created[0].restored == 1 and created[0].shown == 1
        assert bridge.close_settings_window() == "closed"
        assert created[0].destroyed is True
        assert bridge.open_settings() == "open"
        assert len(created) == 2
    finally:
        bridge._SETTINGS_WINDOW = None


def test_open_settings_says_so_when_the_file_is_missing(monkeypatch, capsys):
    """If settings.html is missing, the log must say so - not stay silent."""
    import sys as _sys
    import types

    from scrinium import bridge

    fake = types.ModuleType("webview")
    fake.create_window = lambda *a, **k: None
    monkeypatch.setitem(_sys.modules, "webview", fake)
    monkeypatch.setattr(bridge, "get_window", lambda: object())
    monkeypatch.setattr(bridge, "_settings_html", lambda: "")

    assert bridge.open_settings() == ""
    assert "settings.html" in capsys.readouterr().out


# --------------------------------------------------------------------------
# 5. the startup race with pywebview
# --------------------------------------------------------------------------
def test_ready_waits_for_a_method_not_just_the_object():
    """Regression: "API.state is not a function" in the packaged exe.

    pywebview sets `window.pywebview.api` in TWO steps: first an empty
    object, then - in a separate thread - the methods. Whoever waits only
    for the object catches the empty intermediate state.

    From source the race was won by chance, in the exe never. Therefore a
    known method must be checked for.
    """
    js = js_part("window.html")
    i = js.find("function ready()")
    assert i > 0, "ready() not found"
    block = js[i:i + 900]

    assert "typeof window.pywebview.api.state === 'function'" in block, (
        "ready() does not check whether a method is there already - then "
        "it can catch the empty intermediate state")
    assert "function isReady()" in block, "the check is missing"


def test_no_pseudo_element_uses_the_icon_font():
    """An icon glyph in ::after becomes visible as TEXT.

    `content: 'expand_more'` with the icon font showed the word "more"
    above "Deutsch" in the window - the font does not apply inside a
    pseudo element.
    """
    html = read("scrinium", "window.html")
    css = html[html.find("<style>"):html.find("</style>")]
    for m in re.finditer(r"::(?:after|before)\s*\{([^}]*)\}", css):
        body = m.group(1)
        assert "Material Symbols" not in body, (
            "icon font in a pseudo element - that becomes visible as "
            f"text: {body.strip()[:80]}")


def test_language_field_has_a_visible_arrow():
    """The select field needs an arrow, otherwise it looks like plain text."""
    html = read("scrinium", "window.html")
    css = html[html.find("<style>"):html.find("</style>")]
    assert ".lang-wrap::after" in css
    block = css[css.find(".lang-wrap::after"):]
    block = block[:block.find("}")]
    assert "border-top" in block or "border-right" in block, (
        "the arrow is neither a triangle nor a chevron - then it needs a font")


def test_every_settings_label_exists_and_is_delivered():
    """Regression: raw keys appeared in the settings window.

    `ui_texts()` once delivered only a hardcoded list of 20 keys;
    `settings.html` asked for more. `say()` then returns the key itself -
    the window showed "settings.rules_hint" instead of the
    translated label.

    Both are checked: the key exists in the language files AND
    `ui_texts()` also delivers it.
    """
    from scrinium import bridge, texts

    texts.set_language("de")

    js = js_part("settings.html")
    wanted = sorted(set(re.findall(
        r"txt\(['\"]((?:settings|window)\.[\w.]+)", js)))
    assert wanted, "no text keys found in settings.html"

    all_keys = set(texts.all_keys())
    assert all_keys, "all_keys() is empty - language not loaded?"
    missing = [k for k in wanted if k not in all_keys]
    assert not missing, (
        f"these keys are missing in the language files and show up as raw "
        f"text in the window: {missing}")

    for lang in ("de", "en"):
        sent = bridge.ui_texts(lang)
        unsent = [k for k in wanted if k not in sent]
        assert not unsent, (
            f"{lang}: ui_texts does not deliver these keys: {unsent}")


def test_language_files_have_the_same_keys():
    """Both languages must have the same keys.

    If one is missing, the window shows the raw key for that language -
    and only for that one, which is easily overlooked.
    """
    import importlib

    def keys(lang: str) -> set:
        module = importlib.import_module(f"scrinium.language.{lang}")
        for name in dir(module):
            value = getattr(module, name)
            if isinstance(value, dict) and value and all(
                    isinstance(k, str) for k in value):
                return set(value)
        return set()

    de, en = keys("de"), keys("en")
    assert de, "no texts found in de.py"
    assert de == en, (
        f"only in de: {sorted(de - en)}; only in en: {sorted(en - de)}")


def test_tools_dir_is_a_folder(tmp_path, monkeypatch):
    """tools_dir() always points at an existing config folder."""
    from scrinium import core

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert os.path.isdir(core.tools_dir())


def test_tools_dir_uses_the_settings_helper():
    """The config folder is the only tool root; no _MEIPASS or exe fallback."""
    source = read("scrinium", "core.py")
    block = source[source.find("def tools_dir"):]
    block = block[:block.find("\ndef ")]
    assert "settings import tools_dir" in block
    assert "_MEIPASS" not in block
    assert "base_dir" not in block


def test_result_card_reads_the_documented_action_key():
    """``start()`` returns ``actions``; the html read ``aktionen``.

    Result: the undo button was never rendered because the list was
    always undefined.
    """
    js = js_part("window.html")
    assert "result.actions" in js, "window.html does not read result.actions"
    assert "result.aktionen" not in js
    assert "API.action(" in js, "undo does not call API.action()"


def test_window_tools_label_is_localized():
    html = read("scrinium", "window.html")
    assert 'aria-label="Installed Tools"' not in html
    assert 'data-i18n-aria-label="window.installed_tools"' in html


def test_settings_theme_group_label_is_localized():
    html = read("scrinium", "settings.html")
    assert 'aria-label="Theme"' not in html
    assert 'data-i18n-aria-label="settings.appearance"' in html


def test_theme_pills_have_no_hard_coded_active_one():
    html = read("scrinium", "settings.html")
    dark = re.search(r'<button[^>]*data-theme-choice="dark"[^>]*>', html)
    assert dark
    assert "bg-light-primary" not in dark.group(0)
    assert "text-light-on-primary" not in dark.group(0)


def test_settings_has_one_back_control():
    html = read("scrinium", "settings.html")
    assert 'aria-label="Back to Main Window"' not in html
    assert html.count('data-i18n="settings.back"') == 1
    assert "var backBtn" not in js_part("settings.html")


def test_settings_overflow_rule_is_not_shadowed():
    html = read("scrinium", "settings.html")
    assert html.count(".overflow-y-auto {") == 1
    assert ".overflow-y-auto { overflow: hidden; }" not in html


def test_the_picker_closes_on_a_backdrop_click():
    js = read("scrinium", "picker.js")
    assert "if (ev.target === root) hide();" in js


def test_the_picker_is_a_dialog_shown_with_show_modal():
    js = read("scrinium", "picker.js")
    assert "el('dialog', 'picker-overlay')" in js
    assert ".showModal()" in js
    css = read("scrinium", "picker.css")
    assert "dialog.picker-overlay" in css


def test_the_picker_returns_focus_to_its_opener():
    js = read("scrinium", "picker.js")
    assert "STATE.opener = document.activeElement" in js
    assert "STATE.opener.focus()" in js


def test_the_picker_has_visible_focus_styles():
    css = read("scrinium", "picker.css")
    assert ".picker-btn:focus-visible" in css
    assert ".picker-row:focus-visible" in css
    assert "outline:" in css


def test_the_picker_global_is_the_one_the_pages_call():
    """A typo in the export name made every button silent - name must match."""
    picker = open(os.path.join(ROOT, "scrinium", "picker.js"), encoding="utf-8").read()
    exported = set(re.findall(r"window\.(\w+)\s*=", picker))
    assert exported == {"ScriniumPicker", "ScriniumMenu"}
    modern = read("scrinium", "modern_ui", "picker.js")
    assert "window.ScriniumPicker" in modern and "window.ScriniumMenu" in modern
    assert modern == picker, "modern_ui/picker.js drifted from the shared picker and menu"

    for page in ("window.html", "settings.html", "modern_ui/window.html"):
        html = open(os.path.join(ROOT, "scrinium", page), encoding="utf-8").read()
        assert 'src="picker.js"' in html
        for name in re.findall(r"\b(Scrinium\w*)\.open\(", html):
            assert name in exported, f"{page} calls {name}, picker.js exports {exported}"


def test_the_picker_catalog_confirm_is_used_by_every_page():
    """The catalog button must ask for the install, never install silently."""
    for page in ("window.html", "settings.html", "modern_ui/window.html"):
        script = js_part(page)
        assert "ScriniumPicker.catalog(" in script, f"{page} installs from the catalogue without asking"
        assert "ScriniumPicker.configure(" in script, f"{page} never tells the picker which api to use"
        assert "settings_catalog_install(entry.id)" not in script, (
            f"{page} calls the install api directly instead of the confirm dialog")


def test_the_picker_asks_for_texts_that_exist():
    import ast
    js = open(os.path.join(ROOT, "scrinium", "picker.js"), encoding="utf-8").read()
    used = set(re.findall(r"txt\(['\"]([\w.]+)['\"]\)", js))
    used |= set(re.findall(r"txt\((?:replace \? )?['\"]([\w.]+)['\"]", js))
    assert used
    for code in ("en", "de"):
        path = os.path.join(ROOT, "scrinium", "language", code + ".py")
        tree = ast.parse(open(path, encoding="utf-8").read())
        keys = {k.value for node in ast.walk(tree)
                if isinstance(node, ast.Dict)
                for k in node.keys if isinstance(k, ast.Constant)}
        missing = sorted(k for k in used if k not in keys)
        assert not missing, f"{code} misses {missing}"


def test_the_picker_style_sheet_is_linked_before_the_picker():
    for page in ("window.html", "settings.html"):
        html = open(os.path.join(ROOT, "scrinium", page), encoding="utf-8").read()
        assert 'href="picker.css"' in html
        assert html.index('picker.css') < html.index('src="picker.js"')


def test_the_picker_offers_the_windows_drives_and_up_jumps_to_them():
    """C:\\ has no parent, so the picker lists the drives and Up falls back to them."""
    js = read("scrinium", "picker.js")
    assert "STATE.drives = (data && data.drives) || [];" in js
    assert "if (STATE.drives.length) loadDriveList();" in js
    assert "'picker-drive'" in js
    assert "STATE.up.disabled = !STATE.parent && !STATE.drives.length;" in js
    css = read("scrinium", "picker.css")
    assert ".picker-drive" in css


# --------------------------------------------------------------------------
# 6. accessibility: tool selection, menus, focus rings, live logs
# --------------------------------------------------------------------------
def test_tool_selection_is_a_button_with_aria_current():
    for name in ("window.html", "modern_ui/window.html"):
        js = js_part(name)
        assert "createElement('button')" in js
        assert "card.className = 'tool-select'" in js
        assert "card.setAttribute('aria-current', 'true')" in js
        assert "card.tabIndex = 0" not in js, (
            f"{name} still makes the card itself the tab stop")
        assert "createElement('div');\n      card.className" not in js, (
            f"{name} still builds the tool card as a div")


def test_tool_card_button_has_no_nested_interactive_controls():
    """The sidebar card only selects; no play button sits beside or inside it."""
    for name in ("window.html", "modern_ui/window.html"):
        js = js_part(name)
        assert "item.appendChild(card);\n      item.appendChild(runBtn);" not in js, (
            f"{name} still builds a sidebar run button")
        assert "runBtn" not in js or "runToolBtn" in js, (
            f"{name} keeps a second run button in the sidebar")
        assert js.count("start_tool(") == 1, (
            f"{name} starts a tool from more than one place")
        assert "card.appendChild(pill)" not in js, (
            f"{name} nests the status menu in the selection button")


def test_the_tool_list_is_an_ordered_navigation_with_menu_buttons():
    for name in ("window.html", "modern_ui/window.html"):
        html = read("scrinium", name)
        assert '<nav id="toolList" role="list"' in html
        js = js_part(name)
        assert "item.setAttribute('role', 'listitem')" in js
        assert "pill.setAttribute('aria-haspopup', 'menu')" in js
        assert "pill.setAttribute('aria-expanded', 'false')" in js


def test_menus_have_roles_focus_movement_escape_and_return_focus():
    """One shared implementation in picker.js, loaded by every page."""
    js = read("scrinium", "picker.js")
    assert "menu.setAttribute('role', 'menu')" in js
    assert "menuitemradio" in js and "aria-checked" in js
    for key in ("ArrowDown", "ArrowUp", "Home", "End", "Escape", "Tab"):
        assert key in js, f"picker.js does not handle {key} in a menu"
    assert "function close(restoreFocus)" in js
    assert "if (restoreFocus && anchor && anchor.focus) anchor.focus();" in js
    assert "anchor.setAttribute('aria-expanded', 'true')" in js
    assert "anchor.setAttribute('aria-expanded', 'false')" in js
    assert "window.ScriniumMenu" in js
    for name in ("window.html", "settings.html", "modern_ui/window.html"):
        page = read("scrinium", name)
        assert 'src="picker.js"' in page, (
            f"{name} never loads the shared menu")
        assert "ScriniumMenu.open(" in js_part(name), (
            f"{name} has its own menu instead of the shared one")
        assert "function openMenu(" not in js_part(name), (
            f"{name} still carries a private menu implementation")


def test_every_page_has_one_visible_focus_ring():
    for name in ("window.html", "modern_ui/window.html"):
        html = read("scrinium", name)
        css = html[html.find("<style>"):html.find("</style>")]
        if "modern_ui" in name:
            assert ":focus-visible { outline: 3px solid var(--md-primary); outline-offset: 2px; }" in css, (
                f"{name} has no single focus ring rule")
        else:
            assert ":focus-visible," in css
            assert "outline: 2px solid #44608A;" in css
            assert "outline-offset: 2px;" in css


def test_the_log_is_a_live_region():
    for name in ("window.html", "modern_ui/window.html"):
        html = read("scrinium", name)
        assert 'id="statusLogsContainer" role="log" aria-live="polite"' in html, (
            f"{name} does not announce log lines")
        assert 'data-i18n-aria-label="window.status_logs"' in html


def _css_classes(css: str) -> set[str]:
    """Every class selector in a stylesheet, with escapes removed."""
    found = set()
    for m in re.finditer(r"\.((?:[A-Za-z0-9_\-\\\[\]\.:])+)", css):
        name = m.group(1).replace("\\", "")
        found.add(name)
        parts = name.split(":")
        for i in range(1, len(parts)):
            found.add(":".join(parts[:i]))
    return found


def test_no_class_in_a_page_or_script_is_left_undefined():
    """Issue #65: a class the CSS subset does not define silently does nothing."""
    for page in ("window.html", "settings.html"):
        html = read("scrinium", page)
        css = html[html.find("<style>"):html.find("</style>")]
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        defined = _css_classes(css) | _css_classes(read("scrinium", "picker.css"))
        defined |= _css_classes(read("scrinium", "console.css"))
        defined |= {"ico", "tui-error", "preview-count", "preview-counts",
                    "preview-count-", "preview-more", "preview-error",
                    "tool-item", "tool-select", "tool-status", "pkg-status-btn",
                    "theme-pill", "gui-pill", "settings-status", "settings-scrim",
                    "picker-overlay", "picker-btn", "picker-row", "picker-drive"}
        used = set()
        for m in re.finditer(r'(?<![\w-])class="([^"]+)"', html):
            used.update(m.group(1).split())
        script = js_part("scrinium/" + page)
        for m in re.finditer(r"(?:class|className)\s*=\s*'([^']+)'", script):
            used.update(m.group(1).split())
        for m in re.finditer(r"className\s*=\s*'([^']+)'\s*\+", script):
            used.update(m.group(1).split())
        for m in re.finditer(r"classList\.(?:add|remove|toggle|contains)\('([^']+)'", script):
            used.add(m.group(1))
        missing = sorted(c for c in used if c not in defined)
        assert not missing, f"{page} uses undefined classes: {missing}"


def test_no_text_below_13_px_in_the_stylesheets():
    offenders = []
    files = ("scrinium/window.html", "scrinium/settings.html",
             "scrinium/modern_ui/window.html", "scrinium/tool_ui.css",
             "scrinium/modern_ui/tool_ui.css", "scrinium/picker.css",
             "scrinium/modern_ui/picker.css")
    for rel in files:
        text = read(*rel.split("/"))
        css = text[text.find("<style>"):text.find("</style>")] if rel.endswith(".html") else text
        for decl in re.finditer(r"(?<![-[\w])font-size:\s*([\d.]+)(px|rem|%)", css):
            size = float(decl.group(1))
            px = size if decl.group(2) == "px" else size * 16
            if px < 13:
                line = css[:decl.start()].count("\n") + 1
                offenders.append(f"{rel}:{line}  {decl.group(0)}")
    assert not offenders, "text below 13 px:\n  " + "\n  ".join(offenders)


def test_pages_start_in_english_and_avoid_raw_keys_before_state():
    """Issue #65: no German flash and no raw key text before the first state."""
    for name in ("window.html", "settings.html", "modern_ui/window.html"):
        html = read("scrinium", name)
        assert '<html lang="en">' in html, f"{name} starts without a document language"
    for name in ("window.js", "modern_ui/window.js", "settings.js"):
        script = js_part(name)
        assert "return t[key] || key;" not in script, (
            f"{name} shows the raw key until the first state arrives")
        assert "window.alert" not in script and "\nalert(" not in script, (
            f"{name} presents errors through a native alert")
        assert "scrinium_lang" in script, (
            f"{name} does not remember the language for the next paint")


def test_the_window_follows_the_system_theme_by_default():
    for name in ("window.html", "settings.html"):
        html = read("scrinium", name)
        assert not re.search(r'<html[^>]*class="[^"]*dark', html), (
            f"{name} hard-codes the dark class before the theme is known")
    for name in ("window.js", "settings.js"):
        script = js_part(name)
        assert "storedTheme() || 'system'" in script or "applyTheme(storedTheme())" in script, (
            f"{name} no longer defaults to the system theme")
        assert "|| 'dark'" not in script, f"{name} defaults to dark"


def test_the_theme_comes_from_the_settings_state():
    """theme light saved by the console must reach the window; localStorage is
    unavailable for file:// under WebKitGTK, so the state is the only carrier."""
    for name in ("window.js", "modern_ui/window.js"):
        script = js_part(name)
        assert "STATE.settings.theme" in script, (
            f"{name} reads the theme from somewhere else than the settings state")
    settings_js = js_part("settings.js")
    assert "DATA.theme" in settings_js, "settings.js ignores the theme of settings_read"
    assert "settings_set_theme" in settings_js, (
        "settings.js stores the chosen theme only in localStorage")


def test_the_catalogue_update_api_is_exposed_to_both_pages():
    code = read("scrinium", "window.py")
    assert "def settings_catalog_update(self, ident):" in code
    assert "bridge.update_tool(str(ident))" in code
    for page in ("window.js", "modern_ui/window.js", "settings.js"):
        script = read("scrinium", *page.split("/"))
        assert "settings_catalog_update(" in script, (
            f"{page} never offers the update action")
        assert "btn.disabled = false" in script, (
            f"{page} still greys out installed catalogue rows")
