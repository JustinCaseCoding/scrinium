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
4. ``tools_dir()`` used ``base_dir()``, which for a onefile exe
   points to the folder next to the exe instead of ``_MEIPASS``.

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
    """Only the <script> block - statements about the behaviour of the page."""
    s = read("scrinium", name)
    i = s.rfind("<script>")
    return s[i:] if i >= 0 else ""


# --------------------------------------------------------------------------
# 1. keys: what python returns must be read by the js too
# --------------------------------------------------------------------------
def test_window_reads_the_keys_python_sends():
    """window.html must not invent keys (sprache vs language)."""
    bridge = read("scrinium", "bridge.py")
    m = re.search(r"STATE\[.settings.\] = \{(.*?)\}", bridge, re.S)
    assert m, "settings structure not found"
    sent = set(re.findall(r"['\"](\w+)['\"]:", m.group(1)))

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
    for name in ("window.html", "settings.html"):
        used = set(re.findall(r'data-i18n="([^"]+)"', read("scrinium", name)))
        assert used, f"{name} carries no data-i18n at all"
        missing = sorted(used - keys)
        assert not missing, f"{name} asks for unknown keys: {missing}"


def test_no_label_keeps_a_second_copy_of_its_text():
    """Every data-i18n element must be empty in the markup.

    Text next to the key is a second source of truth: it wins until the
    script runs and hides a missing key.
    """
    for name in ("window.html", "settings.html"):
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
    bridge = read("scrinium", "bridge.py")
    block = bridge[bridge.find("def settings_read"):]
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

    for name in ("window.html", "settings.html"):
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
    for name in ("window.html", "settings.html"):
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
            + ns["tools_datas"] + ns["webview_datas"])
    assert data, "the spec collects nothing"

    sources = {os.path.normcase(str(q)) for q, _ in data}
    expected = os.path.normcase(os.path.join(SCRINIUM, "settings.html"))
    assert expected in sources, (
        "settings.html does not land in the data - open_settings() returns "
        "'' silently in the exe")

    datas_lines = [z.strip() for z in spec.splitlines()
                   if z.strip().startswith("datas=")]
    assert datas_lines, "no datas= line in the spec"
    assert any("html_datas" in z for z in datas_lines), datas_lines


def test_spec_bundles_tools_only_when_the_repo_has_them(monkeypatch):
    """An empty ``tools`` folder must not be dressed up as bundled tools."""
    tools_folder = os.path.join(ROOT, "tools")
    if not os.path.isdir(tools_folder):
        pytest.skip("the repo has no tools folder, there is nothing to bundle")
    monkeypatch.setenv("SCRINIUM_SRC", ROOT)
    pytest.importorskip("PyInstaller", reason="spec head imports PyInstaller hooks")
    spec = read("Scrinium.spec")
    head = spec[:spec.find("a = Analysis(")]
    ns: dict = {}
    exec(compile(head, "Scrinium.spec", "exec"), ns)  # noqa: S102

    targets = [target for _, target in ns["tools_datas"]]
    if not targets:
        pytest.skip("the tools folder holds no sources, so nothing is bundled")
    assert any(z.startswith("tools") for z in targets), (
        f"no tool folder in the data: {targets}")


def test_tools_dir_finds_bundled_tools_in_meipass(tmp_path, monkeypatch):
    """Onefile exe: PyInstaller unpacks into _MEIPASS.

    ``base_dir()`` points to the folder NEXT TO the exe for a onefile
    exe and never hit _MEIPASS - so the sidebar stayed empty in the
    finished program ("not there yet").

    What is checked is the behaviour: with _MEIPASS set, the search must
    happen there. A plain string comparison on "_MEIPASS" would also
    pass with ``meipass = None``.
    """
    from scrinium import core

    meipass = tmp_path / "_MEI123456"
    tool = meipass / "tools" / "meinsortierer"
    tool.mkdir(parents=True)
    (tool / "__init__.py").write_text(
        'NAME = "MySorter"\ndef start():\n    pass\n', encoding="utf-8")

    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(core.sys, "executable",
                        str(tmp_path / "Scrinium.exe"), raising=False)

    found = core.tools_dir()
    assert os.path.normcase(found) == os.path.normcase(str(meipass / "tools")), (
        f"tools_dir() does not look in _MEIPASS: {found}")

    names = [w.name.lower() for w in core.find_tools()]
    assert any("mysorter" in n for n in names), names


def test_tools_dir_prefers_meipass_over_the_exe_folder(tmp_path, monkeypatch):
    """Both folders present: the bundled one wins."""
    from scrinium import core

    meipass = tmp_path / "mei"
    (meipass / "tools" / "gebunden").mkdir(parents=True)
    beside_exe = tmp_path / "neben"
    (beside_exe / "tools" / "dazugelegt").mkdir(parents=True)

    monkeypatch.setattr(core.sys, "frozen", True, raising=False)
    monkeypatch.setattr(core.sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setattr(core.sys, "executable",
                        str(beside_exe / "Scrinium.exe"), raising=False)

    assert os.path.normcase(core.tools_dir()) == \
        os.path.normcase(str(meipass / "tools"))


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
    monkeypatch.setattr(bridge, "_window", lambda: object())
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


def test_open_settings_says_so_when_the_file_is_missing(monkeypatch, capsys):
    """If settings.html is missing, the log must say so - not stay silent."""
    import sys as _sys
    import types

    from scrinium import bridge

    fake = types.ModuleType("webview")
    fake.create_window = lambda *a, **k: None
    monkeypatch.setitem(_sys.modules, "webview", fake)
    monkeypatch.setattr(bridge, "_window", lambda: object())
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

    `settings_texts()` delivered only a hardcoded list of 20 keys;
    `settings.html` asked for more. `say()` then returns the key itself -
    the window showed "settings.rules_hint" instead of the
    translated label.

    Both are checked: the key exists in the language files AND
    `settings_texts()` also delivers it.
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
        sent = bridge.settings_texts(lang)
        unsent = [k for k in wanted if k not in sent]
        assert not unsent, (
            f"{lang}: settings_texts does not deliver these keys: {unsent}")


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


def test_tools_dir_is_a_folder():
    """tools_dir() always points at an existing folder, bundled tools or not."""
    from scrinium import core

    assert os.path.isdir(core.tools_dir())


def test_tools_dir_does_not_create_folders_in_meipass():
    """_MEIPASS is a temp folder - nothing may be created there."""
    source = read("scrinium", "core.py")
    block = source[source.find("def tools_dir"):]
    block = block[:block.find("\ndef ")]
    i_mkdir = block.find("makedirs")
    i_search = block.find("for path in candidates")
    assert i_search > 0 and i_mkdir > i_search, (
        "makedirs runs before the search - that creates folders in _MEIPASS")


def test_result_card_reads_the_documented_action_key():
    """``start()`` returns ``actions``; the html read ``aktionen``.

    Result: the undo button was never rendered because the list was
    always undefined.
    """
    html = read("scrinium", "window.html")
    assert "result.actions" in html, "window.html does not read result.actions"
    assert "result.aktionen" not in html
    assert "API.action(" in html, "undo does not call API.action()"


def test_the_picker_global_is_the_one_the_pages_call():
    """A typo in the export name made every button silent - name must match."""
    picker = open(os.path.join(ROOT, "scrinium", "picker.js"), encoding="utf-8").read()
    exported = set(re.findall(r"window\.(\w+)\s*=", picker))
    assert exported == {"ScriniumPicker"}

    for page in ("window.html", "settings.html"):
        html = open(os.path.join(ROOT, "scrinium", page), encoding="utf-8").read()
        assert 'src="picker.js"' in html
        for name in re.findall(r"\b(Scrinium\w*)\.open\(", html):
            assert name in exported, f"{page} calls {name}, picker.js exports {exported}"


def test_the_picker_asks_for_texts_that_exist():
    import ast
    js = open(os.path.join(ROOT, "scrinium", "picker.js"), encoding="utf-8").read()
    used = set(re.findall(r"txt\(['\"]([\w.]+)['\"]\)", js))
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
