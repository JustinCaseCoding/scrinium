
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time

from . import bridge
from . import errorpage
from . import i18n




def _html_path(gui: str | None = None) -> str:
    if gui is None:
        from .settings import Settings

        gui = Settings.load().gui
    here = os.path.dirname(os.path.abspath(__file__))
    parent = os.path.dirname(here)
    if gui == "modern":
        candidates = [
            os.path.join(here, "modern_ui", "window.html"),
            os.path.join(parent, "scrinium", "modern_ui", "window.html"),
        ]
        if getattr(sys, "frozen", False):
            candidates.insert(0, os.path.join(
                os.path.dirname(sys.executable), "scrinium", "modern_ui", "window.html"))
        for path in candidates:
            if os.path.isfile(path):
                return path
    candidates = [
        os.path.join(here, "window.html"),
        os.path.join(parent, "scrinium", "window.html"),
    ]
    if getattr(sys, "frozen", False):
        candidates.insert(0, os.path.join(
            os.path.dirname(sys.executable), "scrinium", "window.html"))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[0]


def _claim_window_class() -> None:
    """gnome matches the dock entry by wm class, so the name has to be stable."""
    try:
        import gi
        gi.require_version("GLib", "2.0")
        from gi.repository import GLib
    except Exception:
        return
    GLib.set_prgname("scrinium")
    GLib.set_application_name("Scrinium")


def _icon_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    names = ("scrinium.ico",) if sys.platform == "win32" else ("scrinium.png", "scrinium.ico")
    candidates = []
    for name in names:
        candidates += [
            os.path.join(here, name),
            os.path.join(here, "assets", name),
            os.path.join(os.path.dirname(here), "assets", name),
        ]
        if getattr(sys, "frozen", False):
            exe = os.path.dirname(os.path.abspath(sys.executable))
            meipass = getattr(sys, "_MEIPASS", None)
            candidates.append(os.path.join(exe, "assets", name))
            if meipass:
                candidates.append(os.path.join(meipass, "assets", name))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ""


def webview2_present():
    """True when WebView2 is installed machine-wide or only for this user.

    Some installers put the runtime under %LOCALAPPDATA% instead of Program
    Files; the machine-wide check alone said "missing" on those machines.
    """
    import glob

    local = os.environ.get("LOCALAPPDATA", "")
    patterns = [
        r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application\*\msedgewebview2.exe",
        r"C:\Program Files\Microsoft\EdgeWebView\Application\*\msedgewebview2.exe",
    ]
    if local:
        patterns.append(os.path.join(
            local, "Microsoft", "EdgeWebView", "Application", "*",
            "msedgewebview2.exe"))
    for pat in patterns:
        if glob.glob(pat):
            return True
    return False


def _center(width: int, height: int) -> tuple:
    try:
        import ctypes

        user32 = ctypes.windll.user32
        user32.GetSystemMetrics.restype = ctypes.c_int
        sw = user32.GetSystemMetrics(0)
        sh = user32.GetSystemMetrics(1)
        return (max(0, (sw - width) // 2),
                max(0, (sh - height) // 2))
    except Exception:
        return (100, 100)


def _error_page_path() -> str:
    """Where the fallback page is written. Never into the package dir: an
    installed package is read-only and a frozen exe may live in Program Files."""
    try:
        from .settings import config_dir

        return os.path.join(config_dir(), "error-page.html")
    except Exception:
        import tempfile

        return os.path.join(tempfile.gettempdir(), "scrinium-error-page.html")


def start(x: int | None = None, y: int | None = None,
          width: int = 1280, height: int = 820,
          focus: bool = True) -> int:
    if sys.platform == "win32" and not webview2_present():
        print("scrinium: web view2 is missing.")
        print("  window: unavailable.")
        print("  console: use 'scrinium commands'.")
        return 2

    try:
        import webview
    except ImportError as e:
        print(f"scrinium: pywebview missing ({e}).")
        return 3

    html = _html_path()
    if not os.path.isfile(html):
        missing = _error_page_path()
        try:
            os.makedirs(os.path.dirname(missing), exist_ok=True)
            with open(missing, "w", encoding="utf-8") as fh:
                fh.write(errorpage.build(i18n.get_lang()))
            html = os.path.abspath(missing)
        except OSError:
            import tempfile

            fallback = os.path.join(tempfile.gettempdir(), "scrinium-error-page.html")
            try:
                with open(fallback, "w", encoding="utf-8") as fh:
                    fh.write(errorpage.build(i18n.get_lang()))
                html = os.path.abspath(fallback)
            except OSError:
                return 5

    api = bridge_api()

    if x is None or y is None:
        x, y = _center(width, height)

    win = webview.create_window(
        "Scrinium", html,
        js_api=api,
        width=width, height=height,
        x=int(x), y=int(y),
        min_size=(900, 620),
        background_color=_bg_color(),
        transparent=transparent_needed(),
        text_select=False,
        focus=bool(focus),
    )
    bridge.set_window(win)

    _claim_window_class()
    icon = _icon_path()
    if sys.platform == "win32" and icon and not icon.lower().endswith(".ico"):
        icon = ""
    try:
        webview.start(_after_start, **({"icon": icon} if icon else {}))
    except Exception as e:
        print(f"scrinium: window failed to start ({e}).")
        return 4
    return 0


def transparent_needed() -> bool:
    """gtk and macos show a transparent webview; the win32 host stays opaque."""
    return sys.platform != "win32"


def _windows_light() -> bool:
    try:
        import winreg

        with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        ) as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] != 0
    except Exception:
        return False


def _bg_color() -> str:
    """Window colour for the corners: matched to the system theme."""
    if sys.platform == "win32":
        return "#FDF8FD" if _windows_light() else "#141218"
    try:
        res = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            capture_output=True, text=True, timeout=3)
        if "prefer-dark" not in res.stdout:
            return "#FDF8FD"
    except Exception:
        logging.exception("theme: gsettings did not answer")
    return "#141218"


def _children(widget):
    """All child widgets, through containers too. Images cannot have any."""
    for child in getattr(widget, "get_children", lambda: [])():
        yield child
        yield from _children(child)


def _round():
    """Round corners: the webview turns transparent, the window gets the radius."""
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
    except Exception:
        return False

    provider = Gtk.CssProvider()
    provider.load_from_data(
        ("window, window.background { border-radius: 16px;"
         " background-color: %s; background-image: none; }"
         " decoration { border-radius: 16px; box-shadow: none; }" % _bg_color()).encode())
    done = False
    for top in Gtk.Window.list_toplevels():
        screen = top.get_screen()
        if not screen.is_composited():
            continue
        try:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            visual = screen.get_rgba_visual()
            if visual is not None:
                top.set_visual(visual)
            top.set_app_paintable(True)
            Gtk.StyleContext.add_provider(
                top.get_style_context(), provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            clear = Gdk.RGBA(0, 0, 0, 0)
            for child in _children(top):
                if hasattr(child, "override_background_color"):
                    child.override_background_color(Gtk.StateFlags.NORMAL, clear)
                elif hasattr(child, "set_background_color"):
                    child.set_background_color(clear)
        except Exception:
            continue
        done = True
    return done


def _round_windows() -> int:
    """Ask dwm for native rounded corners (Windows 11, attribute 33)."""
    if sys.platform != "win32":
        return 0
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi
    except Exception:
        return 0
    pid = os.getpid()
    handles: list = []
    callback = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def collect(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            handles.append(hwnd)
        return True

    try:
        user32.EnumWindows(callback(collect), 0)
    except Exception:
        return 0
    preference = ctypes.c_int(2)
    applied = 0
    for hwnd in handles:
        try:
            rc = dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(preference), ctypes.sizeof(preference))
            if rc == 0:
                applied += 1
        except Exception:
            continue
    return applied


def _round_windows_later() -> None:
    def attempt() -> None:
        for _ in range(20):
            if _round_windows():
                return
            time.sleep(0.25)

    threading.Thread(target=attempt, daemon=True).start()


def round_later():
    """Call from the api thread: pushes the rounding into the main loop."""
    if sys.platform == "win32":
        _round_windows_later()
        return
    try:
        from gi.repository import GLib
    except Exception:
        return
    GLib.idle_add(_round)


def _after_start():
    round_later()


def bridge_api():
    class Api:
        def state(self):
            return bridge.state()

        def start_tool(self, wid):
            return bridge.start_tool(wid)

        def cancel_tool(self):
            return bridge.cancel_tool()

        def tool_ui(self, wid):
            return bridge.tool_ui(str(wid))

        def tool_ui_event(self, wid, key, values=None):
            return bridge.tool_ui_event(str(wid), str(key), values if isinstance(values, dict) else {})

        def toggle_tool(self, wid, on):
            return bridge.toggle_tool(wid, bool(on))

        def set_language(self, language):
            return bridge.set_language(language)

        def open_settings(self):
            return bridge.open_settings()

        def settings_read(self):
            return bridge.settings_read()

        def settings_set_language(self, lang):
            return bridge.settings_set_language(lang)

        def settings_set_gui(self, gui):
            state = bridge.settings_set_gui(str(gui or ''))
            win = bridge.get_window()
            path = _html_path((state.get('settings') or {}).get('gui'))
            if win is not None and os.path.isfile(path):
                def load():
                    try:
                        win.load_url(path)
                    except Exception:
                        logging.exception('reload gui failed')
                threading.Timer(0.15, load).start()
            return state

        def settings_set_theme(self, theme):
            return bridge.settings_set_theme(str(theme))

        def settings_set_accent(self, accent):
            return bridge.settings_set_accent(str(accent or ''))

        def update_check(self):
            return bridge.update_check(True)

        def update_install(self):
            return bridge.update_install()

        def settings_add_tool(self, path):
            return bridge.settings_tool_add(path)

        def settings_remove_tool(self, path):
            return bridge.settings_tool_remove(path)

        def remove_tool(self, wid):
            return bridge.remove_tool(str(wid))

        def settings_pick_tool_folder(self):
            return bridge.choose_tool_folder()

        def browse(self, path=''):
            return bridge.browse(str(path or ''))

        def install_package(self, path, confirm=False):
            return bridge.install_tool_package(str(path),
                                               confirm=bool(confirm))

        def settings_install_tool_package(self):
            path = bridge.choose_tool_package()
            if not path:
                return {'ok': False, 'message': '', 'cancelled': True}
            return bridge.install_tool_package(path)

        def settings_catalog_read(self):
            return bridge.catalog_read()

        def settings_catalog_install(self, ident, confirm=False):
            return bridge.catalog_install(str(ident), bool(confirm))

        def settings_catalog_update(self, ident):
            return bridge.update_tool(str(ident))

        def tool_commands(self, wid):
            return bridge.tool_commands(str(wid))

        def command_palette(self):
            return bridge.command_palette()

        def dry_run(self, on=None):
            return bridge.dry_run(None if on is None else bool(on))

        def console_set(self, on_start=None, width=None, collapsed=None):
            return bridge.console_set(
                None if on_start is None else str(on_start),
                None if width is None else int(width),
                None if collapsed is None else bool(collapsed))

        def simple_view(self, on=None):
            return bridge.simple_view(None if on is None else bool(on))

        def export_toolcfg(self, path=''):
            return bridge.export_toolcfg(str(path or ''))

        def import_toolcfg(self, path=''):
            return bridge.import_toolcfg(str(path or ''))

        def watch_tool(self, wid):
            return bridge.watch_tool(str(wid))

        def watch_seed(self, wid):
            return bridge.watch_seed(str(wid))

        def console_lines(self, wid='', level='', search='', since=0):
            return bridge.console_lines(str(wid or ''), str(level or ''),
                                        str(search or ''), int(since or 0))

        def console_clear(self, wid=''):
            return bridge.console_clear(str(wid or ''))

        def console_command(self, wid, name, args=None, values=None):
            return bridge.console_command(str(wid or ''), str(name or ''),
                                          args if isinstance(args, list) else [],
                                          values if isinstance(values, dict) else {})

        def console_macro(self, wid, steps=None):
            return bridge.console_macro(str(wid or ''),
                                        steps if isinstance(steps, list) else [])

        def package_details(self, what=None):
            """What a package file or a catalogue entry will install."""
            return bridge.package_details(what if isinstance(what, dict)
                                          else str(what or ''))

        def close_settings(self):
            return bridge.close_settings_window()

        def preview(self, wid):
            return bridge.preview(wid)

        def action(self, wid, key):
            return bridge.action(wid, key)

    return Api()


if __name__ == "__main__":
    sys.exit(start())
