
from __future__ import annotations

import os
import subprocess
import sys
import threading

from . import bridge

ERROR_HTML = """<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<title>Scrinium</title>
<style>
  body { font-family: system-ui, "Segoe UI", "Cantarell", "Noto Sans", sans-serif; background: #141218;
         color: #e6e1e5; display: grid; place-items: center; height: 100vh;
         margin: 0; padding: 2rem; box-sizing: border-box; }
  .card { max-width: 620px; text-align: center; }
  h1 { font-size: 30px; margin: 0 0 1rem; }
  p { font-size: 18px; line-height: 1.6; color: #cac4d0; margin: 0 0 1rem; }
  code { background: #2b2930; padding: .3rem .6rem; border-radius: 6px;
         font-size: 16px; color: #a8c7fa; }
  .small { font-size: 15px; color: #938f99; margin-top: 1.5rem; }
</style></head><body><div class="card">
  <h1>Scrinium braucht eine Komponente</h1>
  <p>Scrinium nutzt die Windows-Webansicht, um seine Oberfläche zu zeichnen.
     Auf diesem Rechner fehlt sie.</p>
  <p>Du kannst sie kostenlos nachinstallieren, danach startet Scrinium ohne
     Neustart.</p>
  <p class="small">Das Sortieren läuft auch ohne Fenster:<br>
     <code>scrinium --once</code></p>
</div></body></html>"""


def _html_path() -> str:
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "window.html"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "scrinium", "window.html"),
    ]
    if getattr(sys, "frozen", False):
        candidates.insert(0, os.path.join(os.path.dirname(sys.executable),
                                          "scrinium", "window.html"))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[0]


def webview2_present():
    import glob
    patterns = [
        r"C:\Program Files (x86)\Microsoft\EdgeWebView\Application\*\msedgewebview2.exe",
        r"C:\Program Files\Microsoft\EdgeWebView\Application\*\msedgewebview2.exe",
    ]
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


def start(x: int | None = None, y: int | None = None,
          width: int = 1280, height: int = 820,
          focus: bool = True) -> int:
    if sys.platform == "win32" and not webview2_present():
        print("scrinium: web view2 is missing.")
        print("  window: unavailable.")
        print("  sorting: 'scrinium --once' still works.")
        return 2

    try:
        import webview
    except ImportError as e:
        print(f"scrinium: pywebview missing ({e}).")
        return 3

    html = _html_path()
    if not os.path.isfile(html):
        missing = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "_fehlt.html")
        with open(missing, "w", encoding="utf-8") as fh:
            fh.write(ERROR_HTML)
        html = missing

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
        text_select=False,
        focus=bool(focus),
    )
    bridge.set_window(win)

    try:
        webview.start(_after_start)
    except Exception as e:
        print(f"scrinium: window failed to start ({e}).")
        return 4
    return 0


def _bg_color() -> str:
    """Window colour for the corners: matched to the system theme."""
    try:
        res = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            capture_output=True, text=True, timeout=3)
        if "prefer-dark" not in res.stdout:
            return "#FDF8FD"
    except Exception:
        pass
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
    provider.load_from_data(b"window { border-radius: 16px; }")
    done = False
    for top in Gtk.Window.list_toplevels():
        screen = top.get_screen()
        if not screen.is_composited():
            continue
        try:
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


def round_later():
    """Call from the api thread: pushes the rounding into the main loop."""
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

        def toggle_tool(self, wid, on):
            return bridge.toggle_tool(wid, bool(on))

        def set_language(self, language):
            return bridge.set_language(language)

        def set_downloads_folder(self, path):
            return bridge.set_downloads_folder(path)

        def choose_folder(self):
            return bridge.choose_folder()

        def open_folder(self):
            return bridge.open_folder()

        def open_settings(self):
            return bridge.open_settings()

        def settings_read(self):
            return bridge.settings_read()

        def settings_set_language(self, lang):
            return bridge.settings_set_language(lang)

        def settings_set_folder(self, path):
            return bridge.settings_set_folder(path)

        def settings_set_min_age(self, seconds):
            return bridge.settings_set_min_age(seconds)

        def settings_add_rule(self, kind, value, target):
            return bridge.settings_rule_add(kind, value, target)

        def settings_remove_rule(self, kind, value):
            return bridge.settings_rule_remove(kind, value)

        def settings_add_tool(self, path):
            return bridge.settings_tool_add(path)

        def settings_remove_tool(self, path):
            return bridge.settings_tool_remove(path)

        def remove_tool(self, wid):
            return bridge.remove_tool(str(wid))

        def settings_pick_folder(self):
            return bridge.choose_folder(pick_only=True)

        def settings_pick_tool_folder(self):
            return bridge.choose_tool_folder()

        def settings_install_tool_package(self):
            path = bridge.choose_tool_package()
            if not path:
                return {'ok': False, 'message': '', 'cancelled': True}
            return bridge.install_tool_package(path)

        def settings_catalog_read(self):
            return bridge.catalog_read()

        def settings_catalog_install(self, ident):
            return bridge.catalog_install(str(ident))

        def settings_set_auto(self, on):
            return bridge.settings_set_auto(bool(on))

        def close_settings(self):
            return bridge.close_settings_window()

        def preview(self, wid):
            return bridge.preview(wid)

        def action(self, wid, key):
            return bridge.action(wid, key)

    return Api()


if __name__ == "__main__":
    sys.exit(start())
