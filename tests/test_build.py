"""The build pipeline: workflow, specs, launchers and the windows helpers.

Issue #74, section 9: the delivered artefacts must be built by CI, the specs
must name only modules that exist, and the frozen exe must carry the stdlib
modules the tools reach for. Windows itself is not required here - every check
is static or runs on a simulated filesystem.
"""

from __future__ import annotations

import ast
import os
import re
import sys
import types

import pytest
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRINIUM = os.path.join(ROOT, "scrinium")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "ci.yml")


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _workflow() -> dict:
    return yaml.safe_load(read(".github", "workflows", "ci.yml"))


def _job_text(job: dict) -> str:
    return "\n".join(step.get("run", "") for step in job.get("steps", []))


def _artifact_paths(job: dict) -> str:
    for step in job.get("steps", []):
        if str(step.get("uses", "")).startswith("actions/upload-artifact"):
            return str(step.get("with", {}).get("path", ""))
    return ""


# --------------------------------------------------------------------------
# 1. the ci workflow
# --------------------------------------------------------------------------
def test_ci_runs_on_pull_requests():
    on = _workflow().get("on", _workflow().get(True))
    assert "pull_request" in on, "ci never runs on a pull_request"
    assert "main" in on.get("push", {}).get("branches", []), (
        "ci no longer runs on push to main")


def test_ci_tests_every_supported_python():
    """pyproject promises >=3.10; the matrix must cover each minor version."""
    minimum = re.search(r'requires-python\s*=\s*">=(\d+)\.(\d+)"', read("pyproject.toml"))
    assert minimum, "requires-python not found in pyproject.toml"
    lowest = (int(minimum.group(1)), int(minimum.group(2)))

    matrix = _workflow()["jobs"]["tests"]["strategy"]["matrix"]["python-version"]
    versions = {tuple(int(p) for p in str(v).split(".")) for v in matrix}
    assert lowest in versions, f"the matrix does not test the promised minimum {lowest}"
    assert len(versions) >= 3, f"only {sorted(versions)} are tested"
    assert all(v >= lowest for v in versions)


def test_ci_builds_a_wheel_install_sh_can_use():
    """install.sh asks GitHub for the *.whl of a release; ci must produce one."""
    job = _workflow()["jobs"]["build"]
    text = _job_text(job)
    assert "python -m build --wheel" in text or "pip wheel" in text, (
        "the build job never produces a wheel")
    assert "*.whl" in _artifact_paths(job), "the wheel is not uploaded"


def test_ci_publishes_sha256_checksums_for_every_binary():
    job = _workflow()["jobs"]["build"]
    text = _job_text(job)
    assert "Get-FileHash" in text and "SHA256" in text, "no checksum step"
    assert "SHA256SUMS.txt" in text, "the checksums are not written to a file"
    assert "SHA256SUMS.txt" in _artifact_paths(job), (
        "the checksum file is not uploaded with the artefacts")


def test_ci_has_a_release_job_for_pushes_to_main():
    jobs = _workflow()["jobs"]
    assert "release" in jobs, "no release job automates publishing"
    job = jobs["release"]
    assert "build" in job.get("needs", []), "release does not wait for the build"
    assert job.get("permissions", {}).get("contents") == "write", (
        "the release job may not write releases")
    assert "refs/tags/v" in job.get("if", ""), (
        "the release job must wait for an explicit version tag")
    text = _job_text(job)
    assert "gh release create" in text, "the release job never publishes"
    assert "gh release view" in text, "no check whether the release already exists"


def test_ci_runs_ruff():
    jobs = _workflow()["jobs"]
    assert "lint" in jobs, "no ruff job"
    text = _job_text(jobs["lint"])
    assert "ruff" in text, "the lint job does not run ruff"
    assert "pip install ruff" in text, "ruff is never installed"


# --------------------------------------------------------------------------
# 2. the specs
# --------------------------------------------------------------------------
def _hiddenimports(spec_name: str) -> set:
    tree = ast.parse(read(spec_name))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id == "Analysis":
            for kw in node.keywords:
                if kw.arg == "hiddenimports":
                    names |= {elt.value for elt in ast.walk(kw.value)
                              if isinstance(elt, ast.Constant)
                              and isinstance(elt.value, str)}
    return names


def _scrinium_module_exists(name: str) -> bool:
    parts = name.split(".")
    assert parts[0] == "scrinium"
    if len(parts) == 1:
        return True
    if len(parts) == 2:
        return (os.path.isfile(os.path.join(SCRINIUM, parts[1] + ".py"))
                or os.path.isdir(os.path.join(SCRINIUM, parts[1])))
    return os.path.isdir(os.path.join(SCRINIUM, *parts[1:]))


def test_specs_hiddenimports_all_exist():
    """Section 9: Installer.spec named scrinium.config, which was never written."""
    for spec_name in ("Scrinium.spec", "Installer.spec"):
        hidden = _hiddenimports(spec_name)
        assert hidden, f"{spec_name} has no hiddenimports"
        for name in sorted(hidden):
            if name.startswith("scrinium."):
                assert _scrinium_module_exists(name), (
                    f"{spec_name} names {name}, which does not exist")


STDLIB_MODULES = (
    "argparse", "ast", "contextlib", "ctypes", "dataclasses", "datetime",
    "glob", "hashlib", "importlib", "inspect", "json", "logging", "math",
    "os", "re", "shutil", "struct", "subprocess", "sys", "tempfile",
    "threading", "time", "traceback", "typing", "urllib", "winreg",
    "zipfile", "zlib",
)


def _imported_stdlib() -> set:
    imported = set()
    for folder, _, files in os.walk(SCRINIUM):
        if "__pycache__" in folder or os.path.basename(folder) == "language":
            continue
        for name in files:
            if not name.endswith(".py"):
                continue
            tree = ast.parse(open(os.path.join(folder, name), encoding="utf-8").read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imported.add(node.module.split(".")[0])
    return imported & set(STDLIB_MODULES)


def test_scrinium_spec_collects_every_stdlib_module_the_package_imports():
    """Section 9: the frozen exe missed stdlib modules only the tools reach for."""
    hidden = {name.split(".")[0] for name in _hiddenimports("Scrinium.spec")}
    # modules every frozen python already carries; only the lazily imported
    # ones need naming in the spec
    always = {"ctypes", "json", "os", "re", "sys", "time", "typing"}
    missing = sorted(_imported_stdlib() - hidden - always)
    assert not missing, (
        f"Scrinium.spec never collects {missing} - in the frozen exe the tool "
        "runner can die on ImportError when it imports them lazily")


# --------------------------------------------------------------------------
# 3. the launchers
# --------------------------------------------------------------------------
def test_start_bat_finds_any_python_install():
    """Section 9: start.bat hardcoded Python312."""
    text = read("start.bat")
    assert "Python312" not in text, "start.bat still hardcodes Python312"
    assert "where %%P" in text or "where pythonw" in text or "where python" in text, (
        "start.bat never searches PATH for a python")
    assert "LOCALAPPDATA" in text, (
        "start.bat never looks in the per-user python folder")


def test_build_bat_and_start_bat_clear_pythonpath():
    for name in ("build.bat", "start.bat"):
        text = read(name)
        assert 'set "PYTHONPATH="' in text, f"{name} leaves PYTHONPATH set"
    assert 'set "PYTHONHOME="' in read("build.bat")


def test_build_bat_offers_the_installer_and_test_mode():
    text = read("build.bat")
    assert "Scrinium.spec" in text and "Installer.spec" in text
    assert "--test" in text
    assert "PyInstaller" in text


# --------------------------------------------------------------------------
# 4. webview2 per-user detection
# --------------------------------------------------------------------------
def test_webview2_detection_also_checks_per_user_install():
    """Section 9: WebView2 is often installed under %LOCALAPPDATA%, not Program Files."""
    source = read("scrinium", "window.py")
    block = source[source.find("def webview2_present"):]
    block = block[:block.find("\ndef ")]
    assert "LOCALAPPDATA" in block, (
        "webview2_present only looks at Program Files; a per-user install is missed")
    assert "EdgeWebView" in block


def test_webview2_present_finds_a_simulated_per_user_launch(tmp_path, monkeypatch):
    from scrinium import window

    local = tmp_path / "LocalAppData"
    exe = local / "Microsoft" / "EdgeWebView" / "Application" / "120.0.1" / "msedgewebview2.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("", encoding="utf-8")

    monkeypatch.setenv("LOCALAPPDATA", str(local))
    monkeypatch.setattr("glob.glob", lambda pattern: [str(exe)]
                        if "EdgeWebView" in pattern else [])
    assert window.webview2_present() is True, (
        "webview2_present misses the per-user EdgeWebView install")


def test_webview2_present_false_when_nothing_is_installed(monkeypatch):
    from scrinium import window

    monkeypatch.setenv("LOCALAPPDATA", "")
    monkeypatch.setattr("glob.glob", lambda pattern: [])
    assert window.webview2_present() is False


# --------------------------------------------------------------------------
# 5. the error page never writes into the read-only package dir
# --------------------------------------------------------------------------
def _fake_webview(monkeypatch, captured):
    fake = types.ModuleType("webview")
    fake.create_window = lambda title, url, **k: captured.update(url=url) or types.SimpleNamespace()
    fake.start = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "webview", fake)


def test_start_does_not_write_into_the_package_folder(tmp_path, monkeypatch):
    """Section 9: _missing.html went into the package dir, read-only when installed."""
    from scrinium import window

    package = tmp_path / "site-packages" / "scrinium"
    package.mkdir(parents=True)
    monkeypatch.setattr(window, "__file__", str(package / "window.py"))
    monkeypatch.setattr(window, "_html_path", lambda *a, **k: str(tmp_path / "gone.html"))
    monkeypatch.setattr(window, "webview2_present", lambda: True)
    monkeypatch.setattr(window, "_center", lambda w, h: (0, 0))
    monkeypatch.setattr(window, "_bg_color", lambda: "#000000")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))

    captured = {}
    _fake_webview(monkeypatch, captured)

    real_open = open

    def guarded_open(path, *args, **kwargs):
        mode = args[0] if args else kwargs.get("mode", "r")
        if "w" in str(mode) and str(package) in str(path):
            raise PermissionError(f"read-only: {path}")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", guarded_open)

    rc = window.start(focus=False)
    assert rc == 0, f"start() returned {rc}"
    assert "gone.html" not in str(captured["url"]), (
        "start() still points the window at the missing page")
    assert package.resolve() not in tmp_path.joinpath(
        os.path.relpath(captured["url"], tmp_path)).resolve().parents[:1]
    assert not (package / "_missing.html").exists(), (
        "the error page was written into the package directory")


def test_error_page_lands_in_the_writable_config_dir(tmp_path, monkeypatch):
    from scrinium import window

    package = tmp_path / "site-packages" / "scrinium"
    package.mkdir(parents=True)
    monkeypatch.setattr(window, "__file__", str(package / "window.py"))
    monkeypatch.setattr(window, "_html_path", lambda *a, **k: str(tmp_path / "gone.html"))
    monkeypatch.setattr(window, "webview2_present", lambda: True)
    monkeypatch.setattr(window, "_center", lambda w, h: (0, 0))
    monkeypatch.setattr(window, "_bg_color", lambda: "#000000")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))

    captured = {}
    _fake_webview(monkeypatch, captured)

    assert window.start(focus=False) == 0
    url = str(captured["url"])
    assert str(package) not in url, f"error page still inside the package: {url}"
    from pathlib import Path

    page = Path(url) if os.path.isabs(url) else tmp_path / url
    assert page.name == "error-page.html"
    assert page.is_file(), f"the error page was not written: {url}"
    assert "Scrinium" in page.read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# 6. the docs describe the behaviour the code has
# --------------------------------------------------------------------------
def test_tool_api_names_settings_and_commands():
    """Section 10: SETTINGS and COMMANDS are part of the contract."""
    doc = read("docs", "tool_api.md")
    assert "## SETTINGS" in doc and "## COMMANDS" in doc
    for token in ("SETTINGS = {", "COMMANDS = {", "<id>.json",
                  "scrinium tool <id> <command>"):
        assert token in doc, f"tool_api.md never mentions {token}"
    assert "tools/<id>.json" in doc


def test_tool_api_does_not_forbid_host_imports():
    """Section 10: tools may import the host; the doc said nothing else is allowed."""
    doc = read("docs", "tool_api.md")
    assert "nothing else is allowed" not in doc
    assert "no imports from" not in doc
    assert "scrinium.texts" in doc and "scrinium.package" in doc


def test_tool_api_separates_documented_helpers_from_internals():
    doc = read("docs", "tool_api.md")
    assert "host internals" in doc, (
        "tool_api.md does not say which host modules are internals")


def test_tool_api_commands_need_a_module_level_function():
    """`scrinium tool <id> <name>` resolves the name on the module."""
    doc = read("docs", "tool_api.md")
    assert "module-level function" in doc, (
        "tool_api.md lets COMMANDS hold anonymous functions")
    assert "run_action(key)" in doc, (
        "tool_api.md must not claim run action= calls a declared command")


def test_docs_have_no_dangling_local_link():
    for name in ("README.md", "docs/tool_api.md"):
        text = read(name)
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            path = target.split("#", 1)[0]
            if not path:
                continue
            assert os.path.exists(os.path.join(ROOT, path)), (
                f"{name} links to a missing file: {target}")


def test_readme_does_not_promise_preview_or_undo_for_every_run():
    """Section 10: preview() and undo are optional, the tool decides."""
    text = read("README.md")
    assert "Preview before every change" not in text, (
        "README.md promises a preview where no preview exists")
    assert "undo every run" not in text.lower(), (
        "README.md promises undo for every run")
    assert "Preview when the tool offers it" in text
    assert "Undo when the tool offers it" in text


def test_readme_layout_tree_names_only_modules_that_exist():
    """Section 10: the layout tree must not list files the package no longer has.

    ``monitors.py`` was removed with the download sorter leftovers, so the
    tree names the modules that are really there.
    """
    text = read("README.md")
    tree = text[text.find("The layout"):text.find("## What the frame gives")]
    names = set(re.findall(r"(?<![\w.])([a-z_]+\.py)\b", tree))
    assert names, "the layout tree names no files"
    for name in sorted(names):
        assert os.path.isfile(os.path.join(ROOT, "scrinium", name)), (
            f"README.md layout tree lists {name}, which scrinium/ does not have")
    assert re.search(r"\bmonitor\.py\b", tree) is None, "README.md still lists monitor.py"
    assert "monitors.py" not in tree, "README.md still lists the removed monitors.py"


def test_readme_lists_the_shared_service_and_tool_ui_modules():
    text = read("README.md")
    tree = text[text.find("The layout"):text.find("## What the frame gives")]
    for name in ("services.py", "tool_ui.py", "tool_commands.py"):
        assert name in tree, f"the layout tree misses {name}"


def test_readme_closes_the_credit_bracket():
    text = read("README.md")
    credits = text[text.find("## Credits"):]
    for line in credits.splitlines():
        if "@JustinCaseCoding" in line or "Hermes Agent" in line:
            assert line.count("(") == line.count(")"), (
                f"unbalanced brackets in credit line: {line}")


def test_readme_does_not_promise_a_tray_autostart_switch():
    """Section 10: nothing wires the tray menu; only the installer flag sets the Run key."""
    text = read("README.md")
    assert "tray menu" not in text.lower(), (
        "README.md promises an autostart switch in the tray")
    assert "--autostart" in text
