# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Scrinium *installer* (scrinium_x86_64_installer.exe).

Self-contained: the payload is added as a binary so a single file carries both
the installer and the app. Run `build.bat installer` (or build_installer.bat)
to produce it - it reuses dist/scrinium_x86_64_portable.exe, so build the app first.
"""

import os
import sys


def _find_project() -> str:
    for base in (os.environ.get("SCRINIUM_SRC", ""), os.getcwd(),
                 os.path.dirname(os.getcwd())):
        if base and os.path.isfile(os.path.join(base, "main.pyw")) and \
                os.path.isdir(os.path.join(base, "scrinium")):
            return os.path.abspath(base)
    raise SystemExit("Installer.spec: project root not found (main.pyw + scrinium/).")


PROJECT = _find_project()
sys.path.insert(0, PROJECT)

from scrinium import INSTALLER_NAME, PORTABLE_NAME

PAYLOAD = os.path.join(PROJECT, "dist", PORTABLE_NAME + ".exe")

if not os.path.exists(PAYLOAD):
    raise SystemExit(
        f"Installer.spec: {PAYLOAD} not found - build the app first "
        f"(python -m PyInstaller Scrinium.spec)."
    )

a = Analysis(
    [os.path.join(PROJECT, "scrinium", "installer.py")],
    pathex=[PROJECT],
    binaries=[(PAYLOAD, ".")],           # the app ships inside the installer
    datas=[],
    hiddenimports=["scrinium", "scrinium.config", "scrinium.platform_win",
                   "scrinium.updater", "scrinium.installer"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["PyQt5", "PyQt6", "PySide2", "PySide6", "matplotlib", "numpy",
              "pandas", "PIL", "pillow", "scipy", "pytest", "customtkinter",
              "tkinter", "pydoc_data", "lib2to3"],
    noarchive=False,
)
pyz = PYZ(a.pure)

from scrinium.version_info import write as _write_version_file

version_file = _write_version_file(
    os.path.join(PROJECT, "build", "version_info_setup.txt"),
    exe=INSTALLER_NAME + ".exe",
)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=INSTALLER_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(PROJECT, "assets", "scrinium.ico")
    if os.path.exists(os.path.join(PROJECT, "assets", "scrinium.ico")) else None,
    version=version_file,
)