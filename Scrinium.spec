# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Scrinium - one-file, windowed exe (scrinium_x86_64_portable.exe).

Notes that cost us 19 MB in v1:
  * pyinstaller-hooks-contrib MUST be installed, otherwise customtkinter's
    data files are not collected and the app dies at runtime.
  * Nothing but customtkinter may be bundled. pystray + Pillow would triple
    the size; the only win32 call left is the app user model id in
    scrinium/platform_win.py.
"""

import os
import sys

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
sys.path.insert(0, PROJECT)

from scrinium import PORTABLE_NAME

assets = os.path.join(PROJECT, "assets")
asset_datas = [(assets, "assets")] if os.path.isdir(assets) else []

# every static file the pages load must ship inside the exe next to the html:
# window.html, settings.html and the scripts/styles both of them link
ui_files = ("window.html", "settings.html", "picker.css", "picker.js",
            "console.css", "console.js", "tool_ui.css", "tool_ui.js",
            "win32.js", "window.js", "settings.js")
html_datas = [
    (os.path.join(PROJECT, "scrinium", name), "scrinium")
    for name in ui_files
    if os.path.isfile(os.path.join(PROJECT, "scrinium", name))
]

modern_ui_files = ("window.html", "theme.js", "scrinium.png", "tool_ui.css",
                   "picker.css", "picker.js", "icons.js", "console.css", "console.js",
                   "tool_ui.js", "win32.js", "window.js")
modern_datas = [
    (os.path.join(PROJECT, "scrinium", "modern_ui", name), "scrinium/modern_ui")
    for name in modern_ui_files
    if os.path.isfile(os.path.join(PROJECT, "scrinium", "modern_ui", name))
]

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

from scrinium.version_info import write as _write_version_file

version_file = _write_version_file(
    os.path.join(PROJECT, "build", "version_info.txt"),
    exe=PORTABLE_NAME + ".exe",
)

a = Analysis(
    [os.path.join(PROJECT, "main.pyw")],
    pathex=[PROJECT],
    binaries=webview_binaries + clr_binaries + pythonnet_binaries,
    datas=asset_datas + html_datas + modern_datas + language_datas + webview_datas,
    hiddenimports=[
        "webview", "webview.platforms.winforms",
        "clr", "pythonnet", "clr_loader", "bottle",
        # the package imports these only inside functions (tool runner,
        # updater, catalogue, packages); pyinstaller misses them otherwise and
        # the frozen exe dies on ImportError as soon as a tool runs
        "argparse", "ast", "contextlib", "dataclasses", "datetime", "glob",
        "hashlib", "importlib.util", "inspect", "logging", "math", "shutil",
        "struct", "subprocess", "tempfile", "threading", "traceback",
        "urllib.error", "urllib.parse", "urllib.request", "winreg", "zipfile",
        "zlib",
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
    name=PORTABLE_NAME,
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