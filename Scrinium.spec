# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Scrinium - one-file, windowed exe.

Notes that cost us 19 MB in v1:
  * pyinstaller-hooks-contrib MUST be installed, otherwise customtkinter's
    data files are not collected and the app dies at runtime.
  * Nothing but customtkinter may be bundled. pystray + Pillow for the tray
    icon would triple the size - the tray is pure ctypes in
    scrinium/platform_win.py instead.
"""

import os

from PyInstaller.utils.hooks import collect_data_files

# PyInstaller does not expose __file__ inside a spec, and the spec may be run
# from another directory. Walk upwards from the CWD until we find the package.
def _find_project() -> str:
    candidates = [os.environ.get("SCRINIUM_SRC", ""), os.getcwd(),
                  os.path.dirname(os.getcwd())]
    for base in candidates:
        if base and os.path.isfile(os.path.join(base, "main.pyw")) and \
                os.path.isdir(os.path.join(base, "scrinium")):
            return os.path.abspath(base)
    raise SystemExit(
        "Scrinium.spec: could not locate the project root (main.pyw + scrinium/). "
        "Run PyInstaller from the repository directory or set SCRINIUM_SRC."
    )


PROJECT = _find_project()
SRC = PROJECT

assets = os.path.join(PROJECT, "assets")
asset_datas = [(assets, "assets")] if os.path.isdir(assets) else []

# the ui is an html file and must ship inside the exe, otherwise the window
# starts with "window.html fehlt"
window_html = os.path.join(PROJECT, "scrinium", "window.html")
html_datas = [(window_html, "scrinium")] if os.path.isfile(window_html) else []

# the settings window is a second html file; without it open_settings()
# returned "" and the settings button did nothing
settings_html = os.path.join(PROJECT, "scrinium", "settings.html")
if os.path.isfile(settings_html):
    html_datas.append((settings_html, "scrinium"))

# bundled tools; without them the sidebar shows "MEINE WERKZEUGE: noch nicht da"
TOOLS_DIR = os.path.join(PROJECT, "tools")


def _sources_only(folder: str, base: str) -> list:
    data = []
    if not os.path.isdir(folder):
        return data
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for file in files:
            if file.endswith((".pyc", ".pyo")):
                continue
            src = os.path.join(root, file)
            rel = os.path.relpath(root, folder)
            target = base if rel == "." else f"{base}/{rel}"
            data.append((src, target.replace("\\", "/")))
    return data


tools_datas = []
if os.path.isdir(TOOLS_DIR):
    for name in sorted(os.listdir(TOOLS_DIR)):
        if name == "__pycache__":
            continue
        tools_datas += _sources_only(os.path.join(TOOLS_DIR, name),
                                    f"tools/{name}")

# the language files ship as .py, but the folder must be bundled as data
# because it is read at runtime, not imported
language_folder = os.path.join(PROJECT, "scrinium", "language")
language_datas = _sources_only(language_folder, "scrinium/language")

# pywebview loads pythonnet and the webview2 loader at runtime; pyinstaller
# must know them or they are missing from the exe
from PyInstaller.utils.hooks import collect_dynamic_libs

webview_datas = collect_data_files("webview")
webview_binaries = collect_dynamic_libs("webview")
clr_binaries = collect_dynamic_libs("clr_loader")
try:
    pythonnet_binaries = collect_dynamic_libs("pythonnet")
except Exception:
    pythonnet_binaries = []

version_file = os.path.join(PROJECT, "build", "version_info.txt")

a = Analysis(
    [os.path.join(PROJECT, "main.pyw")],
    pathex=[PROJECT],
    binaries=webview_binaries + clr_binaries + pythonnet_binaries,
    datas=asset_datas + html_datas + language_datas + tools_datas + webview_datas,
    hiddenimports=[
        "webview", "webview.platforms.winforms",
        "clr", "pythonnet", "clr_loader", "bottle",
    ],
    hookspath=[],
    runtime_hooks=[],
    # Keep the bundle lean: anything here that is not used costs ~1 MB.
    excludes=[
        "PyQt5", "PyQt6", "PySide2", "PySide6",
        "customtkinter",          # unused: the ui is webview2
        "darkdetect",
        "matplotlib", "numpy", "pandas", "PIL", "pillow",
        "scipy", "pytest", "tkinter.test", "unittest",
        # setuptools is a build tool, not a runtime dependency: keeping it in
        # makes hook-distutils alias distutils and the analysis dies with
        # "Target module distutils already imported as ExcludedModule"
        "setuptools", "pkg_resources",
        # do not exclude distutils: pythonnet imports it at runtime and the
        # build fails with "Target module distutils already imported as ExcludedModule"
        "pydoc_data", "lib2to3",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Scrinium",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,                       # windowed GUI, no console
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(PROJECT, "assets", "scrinium.ico")
    if os.path.exists(os.path.join(PROJECT, "assets", "scrinium.ico")) else None,
    version=version_file if os.path.exists(version_file) else None,
)