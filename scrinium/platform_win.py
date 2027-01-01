from __future__ import annotations

import logging
import os
import sys

LOG = logging.getLogger(__name__)

IS_WINDOWS = os.name == "nt"

if IS_WINDOWS:
    import ctypes

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Scrinium.Desktop.1"
        )
    except Exception:
        LOG.exception("app id not set")


def autostart_command(exe: str | None = None) -> str:
    if exe:
        return f'"{os.path.abspath(exe)}"'
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    script = os.path.abspath(sys.argv[0])
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = pyw if os.path.exists(pyw) else sys.executable
    return f'"{exe}" "{script}"'


def is_autostart_enabled() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            value, _ = winreg.QueryValueEx(k, "Scrinium")
            return bool(value)
    except OSError:
        return False


def set_autostart(enabled: bool, exe: str | None = None) -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0,
                            winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, "Scrinium", 0, winreg.REG_SZ,
                                  autostart_command(exe))
            else:
                try:
                    winreg.DeleteValue(k, "Scrinium")
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
